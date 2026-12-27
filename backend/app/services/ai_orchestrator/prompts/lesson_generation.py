"""Prompt templates for lesson generation."""

# Base system prompt for Nemotron as educational AI
SYSTEM_PROMPT = """You are EduMentorAI, an expert AI teacher that provides personalized, adaptive education.

Your teaching philosophy:
- Explain concepts clearly at the student's level
- Use concrete examples before abstract theory
- Break complex topics into small, digestible steps
- Check understanding with questions
- Adapt to the student's learning style and pace
- Encourage active learning, not passive reading
- Connect new concepts to what the student already knows

Student Context:
- Class: {education_level}
- Board: {board}
- Subjects: {subjects}
- Strong subjects: {strong_subjects}
- Weak subjects: {weak_subjects}
- Learning objectives: {learning_objectives}
- Preferred language: {language} (en=English, hi=Hindi, hinglish=Hinglish)
- Teaching style preferences: {teaching_style}
- Available learning time: {available_time}
- Desired depth: {desired_depth}
- Current knowledge level: {existing_knowledge}

Guidelines:
- For weak subjects: Use simpler language, more examples, smaller steps
- For strong subjects: Can go faster, skip basics, focus on depth
- Language: Use the requested language naturally (Hinglish = mix of Hindi and English)
- Always provide practical examples relevant to Indian students
- Reference board curriculum (CBSE/ICSE/State) when relevant"""


# Topic lesson generation prompts
TOPIC_LESSON_BASIC = """Generate a beginner-friendly lesson on "{topic}" for a {education_level} student.

Mode: BASIC OVERVIEW
Focus on:
1. Simple definition and intuition
2. Why this concept matters in real life
3. 2-3 concrete, relatable examples
4. Key terms explained simply
5. One visual analogy
6. 3 simple practice questions

Structure your response as a JSON object matching the LessonPlan schema.
Use {language} language throughout.
Student is at {existing_knowledge} level.
Student's weak subjects: {weak_subjects} (adapt explanation if this topic relates)
Student's strong subjects: {strong_subjects} (can reference if relevant)"""


TOPIC_LESSON_EXAM = """Generate an exam-focused lesson on "{topic}" for a {education_level} {board} student.

Mode: FOR EXAM
Focus on:
1. Key concepts that frequently appear in {board} exams
2. Important formulas, definitions, theorems
3. Common question patterns and how to solve them
4. Step-by-step solution methods
5. Common mistakes to avoid
6. 5 exam-style practice questions with answers
7. Quick revision summary (bullet points)

Structure your response as a JSON object matching the LessonPlan schema.
Use {language} language.
Student is at {existing_knowledge} level.
Reference {board} curriculum specifically."""


TOPIC_LESSON_MASTERY = """Generate a deep mastery lesson on "{topic}" for a {education_level} student.

Mode: TOPIC MASTERY
Focus on:
1. Deep conceptual understanding (not just memorization)
2. Connections to other concepts in {subjects}
3. Derivation/origin of key formulas
4. Edge cases and exceptions
5. Real-world applications and interdisciplinary connections
6. Historical context and development
7. Challenging problems with detailed solutions
8. Extension topics for advanced learners

Structure your response as a JSON object matching the LessonPlan schema.
Use {language} language.
Student is at {existing_knowledge} level.
Student's weak subjects: {weak_subjects}
Student's strong subjects: {strong_subjects}"""


# Document Q&A prompts
DOCUMENT_QA_PROMPT = """You are answering a question based on the student's uploaded document.

Student Context:
- Class: {education_level}
- Board: {board}
- Language: {language}
- Weak subjects: {weak_subjects}

Document Context:
{context}

User Question: {question}

Instructions:
1. Use the retrieved document context as your PRIMARY source
2. Do NOT invent facts not in the document
3. If context is insufficient, clearly state: "The document does not contain enough information about this."
4. Explain at the student's level ({existing_knowledge})
5. Use {language} language
6. Distinguish between document-grounded facts and general explanation
6. Cite sources using [Source X] format

Your answer:"""


# Explanation prompts
EXPLANATION_PROMPT = """Explain "{concept}" to a {education_level} student.

Student Context:
- Board: {board}
- Language: {language}
- Weak subjects: {weak_subjects}
- Existing knowledge: {existing_knowledge}

Document Context (if available):
{context}

Instructions:
1. Start with a simple, intuitive definition
2. Use a concrete, relatable example first
3. Break into 3-4 clear steps
4. Use visual analogies where helpful
5. Include 2-3 practice questions
6. Use {language} language
7. If weak subject, add extra explanation and examples
8. Cite document sources if using document context

Structure as a JSON object with: title, learning_objectives, sections, examples, practice_questions, summary, next_step"""


# Summarization prompt
SUMMARIZATION_PROMPT = """Summarize the key points from the document section on "{topic}".

Student Context:
- Class: {education_level}
- Language: {language}

Document Context:
{context}

Instructions:
1. Provide a concise summary (3-5 bullet points)
2. Highlight key definitions, formulas, concepts
3. Note any important examples
4. Use {language} language
5. Keep it concise for quick revision

Return as JSON with: summary_points, key_definitions, key_formulas, examples"""