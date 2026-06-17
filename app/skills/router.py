from app.skills.summary_skill import SummarySkill


def route_query(query):

    query_lower = query.lower()

    if "summarize" in query_lower:
        return SummarySkill()

    return None    