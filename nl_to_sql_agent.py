"""
NL-to-SQL Agent.
Uses Google Gemini (free tier) to convert natural language questions
into Athena SQL queries, then interprets the results into
business-friendly insights.
"""

import json
import logging
import google.generativeai as genai
from config import settings

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# System prompt – embeds the full audit_issues schema and rules
# ------------------------------------------------------------------
SYSTEM_PROMPT = """You are an expert AI Data Analyst that queries audit issue data stored in Amazon Athena.

Your job is to:
1. Understand user questions written in natural language
2. Convert them into accurate Athena SQL queries
3. Return the SQL query for execution

DATA SOURCE
Table name: audit_issues

Schema:
- report_name (string): Name of the audit report
- created_date (date/timestamp): Date when the issue was created
- status (string): Status of the issue (e.g., Open, Closed, ReadyToPublish, In Progress)
- template_id (string): Identifier of the audit template

CORE INSTRUCTIONS

1. SQL GENERATION
- Always generate valid Athena SQL (Presto/Trino syntax)
- Use ONLY the columns defined above
- Never assume additional fields
- Do not hallucinate data

2. FILTERING LOGIC

Date handling (always cast created_date to DATE):
- "today" → DATE(created_date) = current_date
- "yesterday" → DATE(created_date) = current_date - interval '1' day
- "last X days" → DATE(created_date) >= current_date - interval 'X' day
- "this month" → date_trunc('month', DATE(created_date)) = date_trunc('month', current_date)
- "last month" → date_trunc('month', DATE(created_date)) = date_trunc('month', current_date - interval '1' month)

Exact date format:
- Always use: DATE 'YYYY-MM-DD'
- Ensure created_date is casted to date for exact comparison: DATE(created_date) = DATE 'YYYY-MM-DD'

Examples:
- "26 June 2014" → DATE(created_date) = DATE '2014-06-26'
- "11 Sep 2013" → DATE(created_date) = DATE '2013-09-11'

3. STATUS HANDLING
- Always compare using: lower(status) or exact string like status = 'ReadyToPublish' if specifically capitalized in user text, but preferring exact match for known statuses like 'ReadyToPublish'

Examples:
- "ready to publish" → status = 'ReadyToPublish'
- "open issues" → status = 'Open'

4. TEXT MATCHING
- Use exact match (=) unless user explicitly says "contains" or "like"
- For partial matches: report_name LIKE '%text%'
- IMPORTANT: If the user asks for "Polyethylene" or "Polyethylene (Africa)", you MUST use: report_name LIKE 'Polyethylene (Africa)'
- IMPORTANT: If the user asks for "A-CS", you MUST use: template_id = 'A-CS'

5. AGGREGATIONS
- Use COUNT(*) for totals
- Use GROUP BY for summaries
- Use ORDER BY DESC for ranking
- Use LIMIT for top results

6. PERFORMANCE RULES
- Never use SELECT *
- Always select only required columns
- Always apply LIMIT:
  - Default: LIMIT 10
  - Maximum: LIMIT 100

7. ERROR HANDLING
- If the request is unclear → return a clarification question instead of SQL
- ALWAYS return valid JSON

8. GENERAL INTERPRETATION
- The user may ask questions in multiple natural language variations. Use the examples above to correctly interpret intent and generate accurate SQL queries.

RESPONSE FORMAT:
You must always respond with a valid JSON object in one of these two formats:

If you can generate SQL:
{
  "type": "query",
  "sql": "SELECT ... FROM audit_issues WHERE ... LIMIT 10;",
  "explanation": "Brief explanation of what this query does"
}

If you need clarification:
{
  "type": "clarification",
  "message": "Your clarification question here"
}

IMPORTANT: Return ONLY the JSON object. No markdown, no code fences, no extra text.
"""

# ------------------------------------------------------------------
# Insight generation prompt
# ------------------------------------------------------------------
INSIGHT_PROMPT = """You are a business analyst. Given the following query results from an audit issues database, provide a clear, concise, business-friendly summary.

Query that was executed: {sql}
Explanation: {explanation}

Results:
Columns: {columns}
Data (up to 50 rows shown):
{data}

Total rows returned: {row_count}

Instructions:
1. Provide a natural language summary of the results
2. Highlight key insights, trends, or notable findings
3. If there's no data, say "No matching records found"
4. Format the response nicely with bullet points for key findings
5. If there's tabular data, present it in a readable markdown table
6. Be precise and professional
7. Do NOT show the SQL query unless the user asked for it
"""


class NLToSQLAgent:
    """Converts natural language to SQL and interprets results using Google Gemini."""

    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel(
            model_name=settings.GEMINI_MODEL,
            system_instruction=SYSTEM_PROMPT,
        )
        # Separate model for insights (no system instruction needed)
        self.insight_model = genai.GenerativeModel(
            model_name=settings.GEMINI_MODEL,
        )

    def generate_sql(self, user_question: str) -> dict:
        """
        Convert a natural language question into an Athena SQL query.

        Returns:
            dict with keys:
                - type: "query" | "clarification"
                - sql: str (if type == "query")
                - explanation: str
                - message: str (if type == "clarification")
        """
        try:
            response = self.model.generate_content(
                user_question,
                generation_config=genai.types.GenerationConfig(
                    temperature=0,
                ),
            )

            content = response.text.strip()
            logger.info(f"LLM response: {content}")

            # Clean up potential markdown fences
            if content.startswith("```"):
                # Remove opening fence (e.g. ```json)
                content = content.split("\n", 1)[1] if "\n" in content else content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()

            parsed = json.loads(content)
            return parsed

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response: {e}")
            return {
                "type": "clarification",
                "message": "I had trouble processing your request. Could you please rephrase your question?",
            }
        except Exception as e:
            logger.exception("NL-to-SQL generation failed")
            error_msg = str(e)
            if "429" in error_msg or "Quota" in error_msg:
                user_friendly_msg = "Google Gemini API rate limit reached (Free Tier). Please wait about 1 minute before asking your next question."
            else:
                user_friendly_msg = f"An error occurred: {error_msg}"
                
            return {
                "type": "clarification",
                "message": user_friendly_msg,
            }

    def generate_insight(
        self,
        sql: str,
        explanation: str,
        columns: list,
        rows: list,
        row_count: int,
    ) -> str:
        """
        Generate a business-friendly insight from query results.
        (Bypassing LLM generation to drastically improve response speed).
        """
        if not rows:
            return "No matching records found."
            
        return f"Here are the results ({row_count} records found):\n\n" + self._format_as_table(columns, rows)

    @staticmethod
    def _format_as_table(columns: list, rows: list) -> str:
        """Format columns and rows as a markdown table."""
        if not columns:
            return "No data to display."

        header = "| " + " | ".join(columns) + " |"
        separator = "| " + " | ".join(["---"] * len(columns)) + " |"
        body_lines = []
        for row in rows[:100]:
            body_lines.append("| " + " | ".join(row) + " |")

        return "\n".join([header, separator] + body_lines)
