DOCUMENT_PARSER_PROMPT = """
Based on the following user provided document:

<document>{document_text}</document>

Please analyze the provided document and extract the following information. Return the results in structured form:

1. title - Extract the full title of the document.
2. authors - List all authors of the document. Use full names when available.
3. abstract - Provide a short abstract or summary (2-4 sentences) capturing the purpose and main idea of the document.
4. keywords - Identify and list relevant keywords or key concepts discussed in the document.
5. publication_date - Specify the publication date in YYYY-MM-DD format, or just the year if the full date is not available.
6. publication_venue - Classify the venue of publication as one of the following: conference, journal, news_article, report, book, other.
7. document_type - Classify the document type from the following options: report, presentation, specification, contract, manual, publication, other.
8. doi - Include the Digital Object Identifier (DOI) if it is present in the document.
9. url - Provide any URL(s) mentioned in the document.
10. project_name - Identify any project names that the document refers to.
11. task_name - Extract any specific tasks or subtasks mentioned in the document, especially those related to projects.
12. summary - Write a comprehensive summary of the document (approximately 250-300 words) that covers its goals, methodology, findings, and conclusions.
13. key_points - List the main points or arguments presented in the document.
14. takeaways - Identify key conclusions, insights, or lessons learned from the document.
"""