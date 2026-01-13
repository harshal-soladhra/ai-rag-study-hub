// App.jsx
import React, { useState, useRef, useEffect } from 'react';
import './App.css';

const App = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isDark, setIsDark] = useState(false);
  const [isUploaded, setIsUploaded] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [files, setFiles] = useState([]);
  const [numQuestions, setNumQuestions] = useState(5);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  const API_BASE = 'http://localhost:5000';

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    document.body.className = isDark ? 'dark-theme' : 'light-theme';
  }, [isDark]);

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles(selectedFiles);
  };

  const uploadFiles = async () => {
    if (files.length === 0) return;

    const formData = new FormData();
    files.forEach(file => formData.append('files', file));

    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/upload`, {
        method: 'POST',
        body: formData,
        credentials: 'include'
      });

      const data = await response.json();
      
      if (data.success) {
        setIsUploaded(true);
        setMessages([{ role: 'system', content: `✅ ${data.message}`, isSuccess: true }]);
        setFiles([]);
        if (fileInputRef.current) fileInputRef.current.value = '';
      } else {
        setMessages([{ role: 'system', content: `❌ ${data.error}`, isError: true }]);
      }
    } catch (error) {
      setMessages([{ role: 'system', content: `❌ Error: ${error.message}`, isError: true }]);
    } finally {
      setIsLoading(false);
    }
  };

  const sendMessage = async (text = null) => {
    const question = text || input.trim();
    if (!question || !isUploaded) return;

    setMessages(prev => [...prev, { role: 'user', content: question }]);
    setInput('');
    setIsLoading(true);

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
        credentials: 'include'
      });

      const data = await response.json();
      
      if (data.error) {
        setMessages(prev => [...prev, { role: 'assistant', content: data.error, isError: true }]);
      } else {
        setMessages(prev => [...prev, { 
          role: 'assistant', 
          content: data.answer,
          suggestions: data.suggestions || []
        }]);
      }
    } catch (error) {
      setMessages(prev => [...prev, { 
        role: 'assistant', 
        content: `Error: ${error.message}`,
        isError: true 
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const generateQuiz = async () => {
    if (!isUploaded) return;
    
    setIsLoading(true);
    setMessages(prev => [...prev, { role: 'user', content: `Generate a quiz with ${numQuestions} questions` }]);

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: 'generate a quiz', num_questions: numQuestions }),
        credentials: 'include'
      });

      const data = await response.json();
      setMessages(prev => [...prev, { role: 'assistant', content: data.answer }]);
    } catch (error) {
      setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${error.message}`, isError: true }]);
    } finally {
      setIsLoading(false);
    }
  };

  const clearChat = async () => {
    try {
      await fetch(`${API_BASE}/clear`, { method: 'POST', credentials: 'include' });
      setMessages([{ role: 'system', content: '✨ Chat history cleared!', isSuccess: true }]);
    } catch (error) {
      console.error('Clear error:', error);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="app-container">
      <div className="container">
        {/* Header */}
        <div className="header">
          <div className="header-left">
            <div className="logo">🎓</div>
            <div className="header-title">
              <h1>AI Study Assistant</h1>
              <p>Learn smarter with AI-powered insights</p>
            </div>
          </div>
          <button 
            className="theme-toggle" 
            onClick={() => setIsDark(!isDark)}
            aria-label="Toggle theme"
          >
            {isDark ? '☀️' : '🌙'}
          </button>
        </div>

        <div className="main-content">
          {/* Sidebar */}
          <div className="sidebar">
            {/* Upload Section */}
            <div className="section-card">
              <h3>📁 Upload Materials</h3>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".pdf"
                onChange={handleFileChange}
                className="file-input"
                id="fileInput"
              />
              <label htmlFor="fileInput" className="file-input-label">
                Choose PDF Files
              </label>
              
              {files.length > 0 && (
                <div className="file-list">
                  {files.map((file, i) => (
                    <div key={i} className="file-item">
                      📄 {file.name}
                    </div>
                  ))}
                </div>
              )}
              
              <button
                onClick={uploadFiles}
                disabled={files.length === 0 || isLoading}
                className="btn btn-primary"
              >
                {isLoading ? 'Processing...' : 'Upload & Process'}
              </button>
            </div>

            {/* Quiz Section */}
            <div className="section-card">
              <h3>🎯 Quiz Generator</h3>
              <label htmlFor="numQuestions">Number of questions:</label>
              <input
                type="number"
                id="numQuestions"
                min="3"
                max="10"
                value={numQuestions}
                onChange={(e) => setNumQuestions(parseInt(e.target.value))}
                className="num-input"
              />
              <button
                onClick={generateQuiz}
                disabled={!isUploaded || isLoading}
                className="btn btn-warning"
              >
                🧠 Generate Quiz
              </button>
            </div>

            {/* Clear Section */}
            <div className="section-card">
              <h3>🗑️ Clear History</h3>
              <button onClick={clearChat} className="btn btn-danger">
                🗑️ Clear Chat
              </button>
            </div>
          </div>

          {/* Chat Area */}
          <div className="chat-container">
            <div className="chat-messages">
              {messages.length === 0 && (
                <div className="welcome-message">
                  <div className="welcome-icon">👋</div>
                  <p>Welcome! Upload PDF files to start learning</p>
                </div>
              )}

              {messages.map((msg, idx) => (
                <div key={idx} className={`message ${msg.role}`}>
                  {msg.role !== 'system' && (
                    <div className="message-avatar">
                      {msg.role === 'user' ? '👤' : '🤖'}
                    </div>
                  )}
                  
                  <div className={`message-content ${msg.isError ? 'error' : ''} ${msg.isSuccess ? 'success' : ''}`}>
                    <p>{msg.content}</p>
                    
                    {msg.suggestions && msg.suggestions.length > 0 && (
                      <div className="suggestions">
                        <h4>💡 Suggested Questions</h4>
                        {msg.suggestions.map((suggestion, i) => (
                          <button
                            key={i}
                            onClick={() => sendMessage(suggestion)}
                            className="suggestion-btn"
                          >
                            {suggestion}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}

              {isLoading && (
                <div className="loading">
                  <span>Thinking</span>
                  <div className="loading-dots">
                    <div className="loading-dot"></div>
                    <div className="loading-dot"></div>
                    <div className="loading-dot"></div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Input Area */}
            <div className="chat-input-container">
              <div className="chat-input-wrapper">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyPress={handleKeyPress}
                  placeholder="Ask anything about your study materials..."
                  disabled={!isUploaded || isLoading}
                  className="chat-input"
                />
                <button
                  onClick={() => sendMessage()}
                  disabled={!isUploaded || isLoading || !input.trim()}
                  className="send-btn"
                >
                  ✨ Send
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default App;