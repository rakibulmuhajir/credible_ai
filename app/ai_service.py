import os
import openai
import json

# Configure the OpenAI client to point to the Deepseek API
openai.api_key = os.environ.get("OPENAI_API_KEY")
openai.api_base = "https://api.deepseek.com/v1"

def generate_verdict(article_text: str) -> dict:
    """
    Analyzes an article using an LLM to generate a fact-checking verdict.
    """
    prompt = f"""
    You are a professional fact-checker for a Pakistani organization named Polygraph.
    Your task is to analyze the following article and provide a clear, evidence-based verdict.

    Article Text:
    ---
    {article_text}
    ---

    Based on the text, please perform the following steps:
    1.  **Extract Key Claims:** Identify the top 1-3 primary factual claims made in the article.
    2.  **Analyze Claims:** For each claim, analyze its likely veracity based on general knowledge. You do not have live internet access.
    3.  **Propose a Verdict:** Based on your analysis, choose one of the following verdict labels: "True", "False", "Misleading", "Unverified".
    4.  **Write a Rationale:** Provide a brief, neutral explanation for your verdict in 1-2 sentences.
    5.  **Identify Sources to Check:** List 2-3 independent sources or types of sources a human should check to verify these claims (e.g., "Official government website", "Reputable international news outlets", "Scientific studies from peer-reviewed journals").

    Return your response ONLY as a single, valid JSON object. Do not include any text before or after the JSON.
    Example:
    {{
      "claims": ["Claim 1...", "Claim 2..."],
      "verdict": "Misleading",
      "rationale": "The article correctly states an event occurred but misrepresents the main cause.",
      "sources_to_check": ["Official government website", "World Health Organization"]
    }}
    """

    try:
        response = openai.ChatCompletion.create(
            model="deepseek-chat", # Use the appropriate model name for Deepseek
            messages=[
                {"role": "system", "content": "You are a fact-checking assistant that only responds with JSON."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )

        # Extract and parse the JSON content from the response
        json_response = response.choices[0].message['content']
        return json.loads(json_response)

    except Exception as e:
        # Return a structured error that follows the expected format
        return {
            "claims": [],
            "verdict": "Error",
            "rationale": f"An error occurred while analyzing the article: {str(e)}",
            "sources_to_check": []
        }
