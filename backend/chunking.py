"""Split a document into chunks for semantic search (RAG).

A contract is split by its numbered sections - each section is one topic
(salary, vacation, notice period...), which makes it a natural search unit.
"""


def split_into_sections(text: str) -> list[dict]:
    """Split contract text into its numbered sections.

    A section starts at a line like "סעיף 3 - שכר" and continues until the
    next section. Text before the first section (the parties) is skipped,
    and so is everything from the signatures ("חתימת ...") onward.
    Body lines of a section are joined with a single space.

        split_into_sections("סעיף 1 - שכר\\nשכר הבסיס יעמוד על\\n16,000 ש\\"ח.")
        -> [{"number": 1, "title": "שכר", "text": "שכר הבסיס יעמוד על 16,000 ש\\"ח."}]
    """
    sections =[]
    current= None
    for line in text.splitlines():
        if line.startswith("חתימת"):
            break
        if line.startswith("סעיף "):
            header, title = line.split(" - ", 1)
            number= int(header.replace("סעיף", "").strip())
            current= {"number": number, "title": title.strip(), "text":""}
            sections.append(current)
        elif current is not None:
            if current["text"] == "":
                current["text"]= line.strip()
            else:
                current["text"] += " " + line.strip()   
    return sections     
        
            