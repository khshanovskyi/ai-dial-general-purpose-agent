from typing import Any

from aidial_sdk.chat_completion import Message
from pydantic import StrictStr

from task.tools.deployment.base import DeploymentTool
from task.tools.models import ToolCallParams


class ImageGenerationTool(DeploymentTool):

    async def _execute(self, tool_call_params: ToolCallParams) -> str | Message:
        msg = await super()._execute(tool_call_params)

        if msg.custom_content and msg.custom_content.attachments:
            for attachment in msg.custom_content.attachments:
                if attachment.type in ("image/png", "image/jpeg"):
                    tool_call_params.choice.append_content(f"\n\r![image]({attachment.url})\n\r")

            if not msg.content:
                msg.content = StrictStr(
                    "The image has been successfully generated according to request and shown to user!"
                )

        return msg

    @property
    def deployment_name(self) -> str:
        return "dall-e-3"

    @property
    def name(self) -> str:
        return "image_generation_tool"

    @property
    def description(self) -> str:
        return (
            "Generates an image based on the provided description using DALL-E 3. "
            "Use this tool when the user asks to create, draw, or visualize something as an image. "
            "Choose the most appropriate size and style based on the request. "
            "Do NOT use for charts or data visualizations — use the Python interpreter for those."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "Extensive description of the image that should be generated."
                },
                "size": {
                    "type": "string",
                    "description": "The size of the generated image.",
                    "enum": ["1024x1024", "1024x1792", "1792x1024"],
                    "default": "1024x1024"
                },
                "style": {
                    "type": "string",
                    "description": "The style of the image. 'vivid' is hyperrealistic/dramatic; 'natural' is more realistic.",
                    "enum": ["natural", "vivid"],
                    "default": "natural"
                },
                "quality": {
                    "type": "string",
                    "description": "Image quality. 'hd' creates finer details and greater consistency.",
                    "enum": ["standard", "hd"],
                    "default": "standard"
                }
            },
            "required": ["prompt"]
        }
