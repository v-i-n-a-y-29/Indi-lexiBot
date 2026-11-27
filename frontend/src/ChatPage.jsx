import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Bot, Scale, Send, UserRound } from 'lucide-react';
import './chat.css';

const examples = [
  'What are my consumer rights?',
  'What are the traffic challan rules?',
  'How can I report workplace harassment under the POSH Act?',
];
const maxQuestionLength = 2000;

function AnswerText({ text }) {
  return text.trim().split(/\r?\n[ \t]*\r?\n+/).map((paragraph, index) => (
    <p key={index}>
      {paragraph.split(/\r?\n/).map((line, lineIndex) => {
        const label = line.match(/^([ \t]*(?:[-•] )?)(?:\*\*([^*]+)\*\*(:?)|([\p{L}][\p{L}\p{N} /()-]{0,55}:))(.*)$/u);
        return (
          <span className="chat-answer-line" key={lineIndex}>
            {label
              ? <>{label[1]}<strong>{label[4] ?? label[2] + label[3]}</strong>{label[5]}</>
              : line}
          </span>
        );
      })}
    </p>
  ));
}

export function ChatPage() {
  const [question, setQuestion] = useState('');
  const [messages, setMessages] = useState([]);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState(null);
  const input = useRef(null);
  const transcript = useRef(null);
  const request = useRef(null);

  useEffect(() => {
    document.title = 'Chat | IndiLexiBot';
    return () => request.current?.abort();
  }, []);

  useEffect(() => {
    const panel = transcript.current;
    panel.scrollTop = pending || failure
      ? panel.scrollHeight
      : panel.lastElementChild?.offsetTop ?? 0;
  }, [messages, pending, failure]);

  async function send(text, retry = false) {
    const trimmed = text.trim();
    if (!trimmed || trimmed.length > maxQuestionLength || request.current) return;

    const controller = new AbortController();
    request.current = controller;
    setFailure(null);
    setPending(true);
    if (!retry) {
      setMessages((current) => [...current, { role: 'user', text: trimmed }]);
      setQuestion('');
    }

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: trimmed }),
        signal: controller.signal,
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || typeof result?.answer !== 'string' || !result.answer.trim()) {
        throw new Error(typeof result?.detail === 'string' ? result.detail : '');
      }
      setMessages((current) => [...current, { role: 'assistant', text: result.answer }]);
    } catch (error) {
      if (!controller.signal.aborted) {
        const message = error instanceof TypeError ? '' : error.message;
        setFailure({
          question: trimmed,
          message: message || "Couldn't reach the research service. Make sure the backend is running and try again.",
        });
      }
    } finally {
      request.current = null;
      if (!controller.signal.aborted) setPending(false);
    }
  }

  function submit(event) {
    event.preventDefault();
    void send(question);
  }

  return (
    <div className="chat-page">
      <header className="chat-header">
        <a className="chat-home" href={import.meta.env.BASE_URL}><ArrowLeft aria-hidden="true" /> <span>Return to Home</span></a>
        <a className="brand" href={import.meta.env.BASE_URL}>
          <span className="brand-mark" aria-hidden="true">L</span>IndiLexiBot
        </a>
      </header>
      <main className="chat-main" aria-label="Legal research chat">
        <div className="chat-transcript" ref={transcript} role="log" aria-label="Conversation">
          {messages.length === 0 && (
            <div className="chat-welcome">
              <h1>Welcome to IndiLexiBot</h1>
              <p>Ask about Indian consumer protection, traffic law, or workplace harassment.</p>
              <div className="chat-examples" aria-label="Suggested questions">
                {examples.map((example) => (
                  <button key={example} type="button" onClick={() => {
                    setQuestion(example);
                    input.current.focus();
                  }}>{example}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map(({ role, text }, index) => (
            <article key={index} className={`chat-message chat-message--${role}`}>
              <h2 className="visually-hidden">{role === 'user' ? 'You' : 'IndiLexiBot'}</h2>
              <span className="chat-avatar" aria-hidden="true">
                {role === 'user' ? <UserRound /> : <Scale />}
              </span>
              <div className="chat-bubble">
                {role === 'user' ? <p>{text}</p> : <AnswerText text={text} />}
              </div>
            </article>
          ))}
          {pending && (
            <div className="chat-message chat-message--pending" role="status">
              <span className="chat-avatar" aria-hidden="true"><Bot /></span>
              <span className="chat-dots" aria-hidden="true"><i /><i /><i /></span>
              <span className="visually-hidden">Searching legal documents…</span>
            </div>
          )}
          {failure && (
            <div className="chat-error">
              <p>{failure.message}</p>
              <button type="button" onClick={() => void send(failure.question, true)}>Try again</button>
            </div>
          )}
        </div>
        <form className="chat-composer" onSubmit={submit}>
          <div className="chat-input-row">
            <label className="visually-hidden" htmlFor="chat-question">Your legal question</label>
            <textarea
              id="chat-question"
              ref={input}
              value={question}
              placeholder="Ask about your legal rights…"
              maxLength={maxQuestionLength}
              rows={1}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  void send(question);
                }
              }}
            />
            <button type="submit" disabled={pending || !question.trim()} aria-label="Send question">
              <Send aria-hidden="true" />
            </button>
          </div>
          <p>Press Enter to send • Shift+Enter for a new line</p>
          <p>AI responses provide general legal information. Consult a qualified lawyer for legal advice.</p>
        </form>
      </main>
    </div>
  );
}
