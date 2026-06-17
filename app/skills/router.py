from app.skills.summary_skill import SummarySkill
from app.skills.export_skill import ExportSkill


def route_query(query):

    query_lower = query.lower()

    if "summarize" in query_lower:
        return SummarySkill()

    if "export markdown" in query_lower:
        return ExportSkill("markdown")

    if "export json" in query_lower:
        return ExportSkill("json")

    return None