import base64
import json
from typing import Any, Optional

from aidial_client import Dial
from aidial_sdk.chat_completion import Message, Attachment
from pydantic import StrictStr, AnyUrl

from task.tools.base import BaseTool
from task.tools.py_interpreter._response import _ExecutionResult
from task.tools.mcp.mcp_client import MCPClient
from task.tools.mcp.mcp_tool_model import MCPToolModel
from task.tools.models import ToolCallParams


class PythonCodeInterpreterTool(BaseTool):
    """
    Uses https://github.com/khshanovskyi/mcp-python-code-interpreter PyInterpreter MCP Server.

    ⚠️ Pay attention that this tool will wrap all the work with PyInterpreter MCP Server.
    """

    def __init__(
            self,
            mcp_client: MCPClient,
            mcp_tool_models: list[MCPToolModel],
            tool_name: str,
            dial_endpoint: str,
    ):
        """
        :param tool_name: it must be actual name of tool that executes code. It is 'execute_code'.
            https://github.com/khshanovskyi/mcp-python-code-interpreter/blob/main/interpreter/server.py#L303
        """
        self.dial_endpoint = dial_endpoint
        self._mcp_client = mcp_client

        self._code_execute_tool: Optional[MCPToolModel] = None
        for model in mcp_tool_models:
            if model.name == tool_name:
                self._code_execute_tool = model
                break

        if not self._code_execute_tool:
            raise ValueError(
                f"PythonCodeInterpreterTool could not find a tool named '{tool_name}' in the MCP server."
            )

    @classmethod
    async def create(
            cls,
            mcp_url: str,
            tool_name: str,
            dial_endpoint: str,
    ) -> 'PythonCodeInterpreterTool':
        """Async factory method to create PythonCodeInterpreterTool"""
        mcp_client = await MCPClient.create(mcp_url)
        tools = await mcp_client.get_tools()
        return cls(
            mcp_client=mcp_client,
            mcp_tool_models=tools,
            tool_name=tool_name,
            dial_endpoint=dial_endpoint,
        )

    @property
    def show_in_stage(self) -> bool:
        return False

    @property
    def name(self) -> str:
        return self._code_execute_tool.name

    @property
    def description(self) -> str:
        return self._code_execute_tool.description

    @property
    def parameters(self) -> dict[str, Any]:
        return self._code_execute_tool.parameters

    async def _execute(self, tool_call_params: ToolCallParams) -> str | Message:
        arguments = json.loads(tool_call_params.tool_call.function.arguments)
        code = arguments["code"]
        session_id = arguments.get("session_id")

        stage = tool_call_params.stage
        stage.append_content("## Request arguments: \n")
        stage.append_content(f"```python\n\r{code}\n\r```\n\r")

        if session_id and session_id != 0:
            stage.append_content(f"**session_id**: {session_id}\n\r")
        else:
            stage.append_content("New session will be created\n\r")

        stage.append_content("## Response: \n")

        raw_result = await self._mcp_client.call_tool(self.name, arguments)
        execution_result_json = json.loads(raw_result)
        execution_result = _ExecutionResult.model_validate(execution_result_json)

        if execution_result.files:
            dial_client = Dial(
                base_url=self.dial_endpoint,
                api_key=tool_call_params.api_key,
            )
            files_home = dial_client.my_appdata_home()

            for file in execution_result.files:
                file_name = file.name
                mime_type = file.mime_type

                resource = await self._mcp_client.get_resource(AnyUrl(file.uri))

                if mime_type.startswith('text/') or mime_type in ('application/json', 'application/xml'):
                    file_data = resource.encode('utf-8')
                else:
                    file_data = base64.b64decode(resource)

                upload_url = f"files/{(files_home / file_name).as_posix()}"
                print(upload_url)

                dial_client.files.upload(url=upload_url, file=file_data)

                attachment = Attachment(
                    url=StrictStr(upload_url),
                    type=StrictStr(mime_type),
                    title=StrictStr(file_name),
                )
                stage.add_attachment(attachment)
                tool_call_params.choice.add_attachment(attachment)

            execution_result_json["instructions"] = (
                "Generated files have been provided to user, DON'T include links to them in response!"
            )

        if execution_result.output:
            execution_result.output = [out[:1000] for out in execution_result.output]

        stage.append_content(f"```json\n\r{execution_result.model_dump_json(indent=2)}\n\r```\n\r")

        return StrictStr(execution_result.model_dump_json())
