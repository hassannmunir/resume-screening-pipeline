from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def score_resume(resume_text: str, job_description: str) -> float:
    """
    Compares resume text against a job description using TF-IDF + cosine similarity.
    Returns a similarity score between 0 and 1 (higher = better match).
    """
    documents = [resume_text, job_description]

    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf_matrix = vectorizer.fit_transform(documents)

    similarity_score = cosine_similarity(tfidf_matrix[0], tfidf_matrix[1])[0][0]

    return round(float(similarity_score), 4)