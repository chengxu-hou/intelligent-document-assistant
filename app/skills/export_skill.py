import os
import json
from datetime import datetime

from app.skills.base import BaseSkill


class ExportSkill(BaseSkill):

    os.makedirs(
        "outputs",
        exist_ok=True
    )

    def run(self, chat_history):

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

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

        return {
            "answer":
            f"Markdown exported:\n{file_path}",
            "sources": []
        }