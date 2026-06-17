import os
import json
from datetime import datetime

from app.skills.base import BaseSkill


class ExportSkill(BaseSkill):

    def __init__(self, export_type):
        self.export_type = export_type

    def run(self, chat_history):

        os.makedirs(
            "outputs",
            exist_ok=True
        )

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        if self.export_type == "markdown":

            file_path = (
                f"outputs/chat_{timestamp}.md"
            )

            with open(
                file_path,
                "w",
                encoding="utf-8"
            ) as f:

                f.write("# Chat Export\n\n")

                for chat in chat_history:

                    f.write(
                        f"## Question\n"
                    )

                    f.write(
                        f"{chat['question']}\n\n"
                    )

                    f.write(
                        f"## Answer\n"
                    )

                    f.write(
                        f"{chat['response']}\n\n"
                    )

        elif self.export_type == "json":

            file_path = (
                f"outputs/chat_{timestamp}.json"
            )

            with open(
                file_path,
                "w",
                encoding="utf-8"
            ) as f:

                json.dump(
                    chat_history,
                    f,
                    ensure_ascii=False,
                    indent=4
                )

        return {
            "answer":
            f"Export completed:\n{file_path}",
            "sources": []
        }