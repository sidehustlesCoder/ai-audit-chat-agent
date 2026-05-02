"""
Athena Query Service.
Handles SQL query execution against Amazon Athena and result parsing.
"""

import time
import logging
import boto3
from config import settings

logger = logging.getLogger(__name__)


class AthenaQueryService:
    """Executes SQL queries against Amazon Athena and returns structured results."""

    def __init__(self):
        self.client = boto3.client(
            "athena",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        self.database = settings.ATHENA_DATABASE
        self.s3_output = settings.ATHENA_S3_OUTPUT
        self.workgroup = settings.ATHENA_WORKGROUP

    def execute_query(self, sql: str) -> dict:
        """
        Execute an SQL query on Athena and return results.

        Returns:
            dict with keys:
                - success (bool)
                - columns (list[str])
                - rows (list[list[str]])
                - row_count (int)
                - error (str | None)
        """
        try:
            logger.info(f"Executing Athena query: {sql}")

            # Start query execution
            response = self.client.start_query_execution(
                QueryString=sql,
                QueryExecutionContext={"Database": self.database},
                ResultConfiguration={"OutputLocation": self.s3_output},
                WorkGroup=self.workgroup,
            )
            query_execution_id = response["QueryExecutionId"]
            logger.info(f"Query execution ID: {query_execution_id}")

            # Poll for completion
            status = self._wait_for_query(query_execution_id)

            if status == "SUCCEEDED":
                return self._fetch_results(query_execution_id)
            else:
                error_reason = self._get_error_reason(query_execution_id)
                logger.error(f"Query failed: {error_reason}")
                return {
                    "success": False,
                    "columns": [],
                    "rows": [],
                    "row_count": 0,
                    "error": error_reason,
                }

        except Exception as e:
            logger.exception("Athena query execution failed")
            return {
                "success": False,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "error": str(e),
            }

    def _wait_for_query(self, query_execution_id: str, max_wait: int = 60) -> str:
        """Poll Athena until the query finishes or times out."""
        elapsed = 0
        interval = 1
        while elapsed < max_wait:
            response = self.client.get_query_execution(
                QueryExecutionId=query_execution_id
            )
            state = response["QueryExecution"]["Status"]["State"]
            if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
                return state
            time.sleep(interval)
            elapsed += interval
            # Back off slightly
            interval = min(interval * 1.5, 5)

        return "TIMEOUT"

    def _fetch_results(self, query_execution_id: str) -> dict:
        """Fetch and structure query results from Athena."""
        results = self.client.get_query_results(
            QueryExecutionId=query_execution_id
        )

        result_set = results["ResultSet"]
        rows_raw = result_set["Rows"]

        if not rows_raw:
            return {
                "success": True,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "error": None,
            }

        # First row is header
        columns = [col.get("VarCharValue", "") for col in rows_raw[0]["Data"]]
        data_rows = []
        for row in rows_raw[1:]:
            data_rows.append(
                [cell.get("VarCharValue", "") for cell in row["Data"]]
            )

        # Handle pagination
        while "NextToken" in results:
            results = self.client.get_query_results(
                QueryExecutionId=query_execution_id,
                NextToken=results["NextToken"],
            )
            for row in results["ResultSet"]["Rows"]:
                data_rows.append(
                    [cell.get("VarCharValue", "") for cell in row["Data"]]
                )

        return {
            "success": True,
            "columns": columns,
            "rows": data_rows,
            "row_count": len(data_rows),
            "error": None,
        }

    def _get_error_reason(self, query_execution_id: str) -> str:
        """Extract the failure reason from a failed query."""
        try:
            response = self.client.get_query_execution(
                QueryExecutionId=query_execution_id
            )
            return response["QueryExecution"]["Status"].get(
                "StateChangeReason", "Unknown error"
            )
        except Exception:
            return "Could not retrieve error details"
