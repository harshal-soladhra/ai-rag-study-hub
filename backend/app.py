# app.py - WITH CONVERSATION MEMORY
from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import PyPDF2
from dotenv import load_dotenv
import uuid
import requests
import json

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Enable CORS for React
CORS(app, supports_credentials=True)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Store user data with conversation history
user_sessions = {}

def extract_text_from_pdf(pdf_path):
    """Extract text from PDF"""
    text = []
    with open(pdf_path, 'rb') as file:
        pdf_reader = PyPDF2.PdfReader(file)
        for page in pdf_reader.pages:
            text.append(page.extract_text())
    return "\n\n".join(text)

def chunk_text(text, chunk_size=1000, overlap=100):
    """Split text into chunks"""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return chunks

def call_groq(messages, temperature=0.3):
    """Call Groq API"""
    api_key = os.getenv("GROQ_API_KEY")
    
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": "llama-3.1-8b-instant",
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 2000
        }
    )
    
    return response.json()['choices'][0]['message']['content']

def find_relevant_chunks(question, chunks, top_k=3):
    """Simple keyword-based retrieval"""
    question_words = set(question.lower().split())
    
    scored_chunks = []
    for chunk in chunks:
        chunk_words = set(chunk.lower().split())
        score = len(question_words & chunk_words)
        scored_chunks.append((score, chunk))
    
    scored_chunks.sort(reverse=True)
    return [chunk for score, chunk in scored_chunks[:top_k] if score > 0]

def format_conversation_history(chat_history):
    """Format conversation history for context"""
    if not chat_history:
        return "No previous conversation."
    
    # Get last 5 exchanges
    recent = chat_history[-5:]
    formatted = []
    for item in recent:
        formatted.append(f"User: {item['q']}")
        formatted.append(f"Assistant: {item['a']}")
    
    return "\n".join(formatted)

def answer_question(question, chunks, chat_history):
    """Answer question using RAG with memory"""
    relevant = find_relevant_chunks(question, chunks)
    
    # Build conversation context
    conversation_context = format_conversation_history(chat_history)
    
    if not relevant:
        # Check if question is about conversation history
        if any(word in question.lower() for word in ['my name', 'i said', 'i told', 'remember', 'earlier']):
            prompt = f"""Based on our conversation history, answer this question:

Conversation History:
{conversation_context}

Question: {question}

Answer the question based on what the user told you in the conversation. Be specific and reference what they said."""
            
            messages = [{"role": "user", "content": prompt}]
            answer = call_groq(messages)
            suggestions = []
            return answer, suggestions
        
        return "❌ I don't have this information in the uploaded documents.", []
    
    context = "\n\n".join(relevant)
    
    prompt = f"""You are a helpful AI study assistant with memory of our conversation.

Our Conversation History:
{conversation_context}

Context from documents:
{context}

Current Question: {question}

Instructions:
1. REMEMBER information from our conversation history (like the user's name, preferences, etc.)
2. Answer using BOTH the conversation history AND the document context
3. If the question is about something the user told you earlier, reference that
4. If not in context, say: "I don't have this information in the uploaded documents."
5. Explain in simple English with examples
6. Be encouraging and personal

Answer:"""

    messages = [{"role": "user", "content": prompt}]
    answer = call_groq(messages)
    
    # Generate suggestions
    suggestions = generate_suggestions(answer, context)
    
    return answer, suggestions

def generate_suggestions(answer, context):
    """Generate follow-up questions"""
    prompt = f"""Based on this answer and context, suggest 3 follow-up questions a student might ask.

Answer: {answer}

Context: {context[:500]}

Provide ONLY 3 questions, one per line, numbered 1-3."""

    messages = [{"role": "user", "content": prompt}]
    
    try:
        result = call_groq(messages, temperature=0.7)
        lines = [l.strip() for l in result.split('\n') if l.strip() and any(c.isalnum() for c in l)]
        questions = []
        for line in lines[:3]:
            clean = line.lstrip('0123456789.)- ')
            if clean:
                questions.append(clean)
        return questions[:3]
    except:
        return ["Can you explain this further?", "What are some examples?", "How does this relate to other concepts?"]

def generate_quiz(chunks, num_questions=5):
    """Generate quiz from documents"""
    context = "\n\n".join(chunks[:5])
    
    prompt = f"""Generate {num_questions} multiple-choice questions based on this content:

{context[:2000]}

Format EXACTLY as:
Question 1: [question text]
A) [option]
B) [option]
C) [option]
D) [option]
Correct Answer: [A/B/C/D]

Question 2: [question text]
...

Generate the quiz now:"""

    messages = [{"role": "user", "content": prompt}]
    return call_groq(messages, temperature=0.5)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_files():
    if 'files' not in request.files:
        return jsonify({'error': 'No files uploaded'}), 400
    
    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({'error': 'No files selected'}), 400
    
    # Get or create user session
    if 'user_id' not in session:
        session['user_id'] = str(uuid.uuid4())
    
    user_id = session['user_id']
    
    try:
        all_text = []
        file_count = 0
        
        for file in files:
            if file and file.filename.endswith('.pdf'):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{user_id}_{filename}")
                file.save(filepath)
                
                text = extract_text_from_pdf(filepath)
                all_text.append(text)
                file_count += 1
                
                # Clean up file
                os.remove(filepath)
        
        # Combine and chunk all text
        combined_text = "\n\n".join(all_text)
        chunks = chunk_text(combined_text)
        
        # Initialize or update user session with empty chat history
        user_sessions[user_id] = {
            'chunks': chunks,
            'chat_history': []  # Store full conversation
        }
        
        return jsonify({
            'success': True,
            'message': f'Processed {file_count} PDFs into {len(chunks)} chunks!',
            'num_files': file_count
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    if 'user_id' not in session:
        return jsonify({'error': 'Session not found'}), 400
        
    user_id = session['user_id']
    
    if user_id not in user_sessions:
        return jsonify({'error': 'Please upload PDFs first'}), 400
    
    data = request.json
    question = data.get('question', '')
    
    if not question:
        return jsonify({'error': 'No question provided'}), 400
    
    try:
        user_data = user_sessions[user_id]
        
        # Check for quiz request
        if any(kw in question.lower() for kw in ['quiz', 'test', 'questions']):
            num_q = data.get('num_questions', 5)
            quiz = generate_quiz(user_data['chunks'], num_q)
            return jsonify({
                'answer': quiz,
                'suggestions': [],
                'is_quiz': True
            })
        
        # Answer question with memory
        answer, suggestions = answer_question(
            question, 
            user_data['chunks'],
            user_data['chat_history']
        )
        
        # Store in history (IMPORTANT: This maintains memory!)
        user_data['chat_history'].append({
            'q': question,
            'a': answer
        })
        
        return jsonify({
            'answer': answer,
            'suggestions': suggestions,
            'is_quiz': False
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/clear', methods=['POST'])
def clear_chat():
    if 'user_id' in session:
        user_id = session['user_id']
        if user_id in user_sessions:
            # Clear only chat history, keep chunks
            user_sessions[user_id]['chat_history'] = []
    return jsonify({'success': True})

@app.route('/history', methods=['GET'])
def get_history():
    if 'user_id' not in session:
        return jsonify({'history': []})
    
    user_id = session['user_id']
    if user_id not in user_sessions:
        return jsonify({'history': []})
    
    return jsonify({'history': user_sessions[user_id]['chat_history']})



if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 AI Study Assistant with Memory - Starting...")
    print("="*60)
    print("\n📍 Backend running on:")
    print("   → http://localhost:5000")
    print("\n💡 React UI will be at:")
    print("   → http://localhost:8501 (Claude Artifacts)")
    print("\n✨ Features:")
    print("   - Conversation Memory (remembers what you say)")
    print("   - Dark/Light Mode Toggle")
    print("   - RAG-based Q&A")
    print("\n⚡ Press CTRL+C to stop")
    print("="*60 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)