import { useEffect, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Briefcase, Car, CircleAlert, CircleCheck, Database, House, Scale,
  ScrollText, Shield, ShoppingCart, Zap,
} from 'lucide-react';
import { ChatPage } from './ChatPage.jsx';
import './styles.css';

const chatUrl = `${import.meta.env.BASE_URL}chat`;
const art = (name) => `${import.meta.env.BASE_URL}illustrations/${encodeURIComponent(name)}.svg`;
const stackMedia = '(min-width: 1024px) and (min-height: 551px) and (prefers-reduced-motion: no-preference)';

const topics = [
  { title: 'Consumer Rights', body: 'Understand refund policies, warranty claims, defective products, and the Consumer Protection Act 2019.', Icon: ShoppingCart, image: 'Knowledge Base 2' },
  { title: 'Traffic Laws', body: 'Navigate challans, license rules, vehicle registration, accident procedures, and Motor Vehicles Act.', Icon: Car, image: 'Knowledge Base 3' },
  { title: 'Civil Matters', body: 'Understand civil suits, contracts, family law, marriage, divorce, and succession rights.', Icon: Scale, image: 'Knowledge Base 4' },
  { title: 'Labor Laws', body: 'Know your workplace rights, termination rules, wages, PF, gratuity, and employment contracts.', Icon: Briefcase, image: 'Knowledge Base 4' },
  { title: 'Property Rights', body: 'Learn about tenant rights, rental agreements, property disputes, and land ownership laws.', Icon: House, image: 'Knowledge Base 1' },
];

const comparison = [
  {
    title: 'The Problem', mark: '✗', image: 'Problem', Icon: CircleAlert,
    points: [
      'Hours spent searching through complex legal documents',
      'Expensive lawyer consultations for simple queries',
      "Confusing legal jargon that's hard to understand",
      'Outdated information from unreliable sources',
    ],
  },
  {
    title: 'The Solution', mark: '✓', image: 'Solution', Icon: CircleCheck,
    points: [
      'Instant answers in plain, understandable language',
      'Free access to legal knowledge 24/7',
      'Information from official, verified sources',
      'Relevant legal references in one place',
    ],
  },
];

const steps = [
  ['Ask', 'Type your legal question in plain English or Hindi. No legal jargon required.'],
  ['Analyze', 'IndiLexiBot searches through official legal documents using RAG technology.'],
  ['Answer', 'Receive clear, accurate answers with references to relevant laws and sections.'],
];

const trust = [
  { title: 'RAG Technology', body: 'Retrieval-Augmented Generation ensures answers are grounded in actual legal documents.', Icon: Database, image: 'RAG' },
  { title: 'Official Sources', body: 'Information sourced from government websites, legal databases, and verified acts.', Icon: Shield, image: 'Official Sources' },
  { title: 'Efficient Research', body: 'Find relevant legal information without searching through lengthy documents yourself.', Icon: Zap, image: 'Always Current' },
];

function Artwork({ name, className = '' }) {
  return <img className={`artwork ${className}`} src={art(name)} alt="" loading="lazy" />;
}

function ChatLink({ className = '' }) {
  return (
    <a className={`chat-link ${className}`} href={chatUrl}>
      <span className="chat-label">Start Chatting</span>
      <span className="chat-label-short">Chat</span>
      <span aria-hidden="true">→</span>
    </a>
  );
}

function IconTile({ Icon, className = '' }) {
  return <span className={`icon-tile ${className}`}><Icon aria-hidden="true" /></span>;
}

function InfoCard({ title, body, Icon, image, className }) {
  return (
    <article className={`info-card ${className}`}>
      {image && <Artwork name={image} />}
      <div className="card-content">
        <IconTile Icon={Icon} />
        <div><h3>{title}</h3><p>{body}</p></div>
      </div>
    </article>
  );
}

function KnowledgeSection() {
  const stackRef = useRef(null);

  useEffect(() => {
    const stack = stackRef.current;
    const track = stack.querySelector('.topic-track');
    const canStack = window.matchMedia(stackMedia);
    let frame;

    function updateStack() {
      frame = undefined;
      if (!canStack.matches) return;
      const step = track.getBoundingClientRect().height;
      const progress = Math.max(0, Math.min(topics.length - 1, -stack.getBoundingClientRect().top / step));
      stack.style.setProperty('--progress', progress);
    }

    function scheduleUpdate() {
      if (frame === undefined) frame = requestAnimationFrame(updateStack);
    }

    updateStack();
    window.addEventListener('scroll', scheduleUpdate, { passive: true });
    window.addEventListener('resize', scheduleUpdate);
    canStack.addEventListener('change', scheduleUpdate);
    return () => {
      window.removeEventListener('scroll', scheduleUpdate);
      window.removeEventListener('resize', scheduleUpdate);
      canStack.removeEventListener('change', scheduleUpdate);
      if (frame !== undefined) cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <section className="knowledge" aria-labelledby="knowledge-title">
      <div className="container knowledge-grid">
        <div className="knowledge-side">
          <div className="knowledge-intro">
            <Artwork name="Knowledge Base" />
            <div className="foreground">
              <span className="eyebrow">Knowledge Base</span>
              <h2 id="knowledge-title">Scope of <em>Legal Knowledge</em></h2>
              <p>IndiLexiBot covers the most common legal scenarios Indian citizens face daily. Powered by official government sources and legal databases.</p>
            </div>
          </div>
        </div>
        <div className="topic-stack" ref={stackRef}>
          {topics.map((topic, index) => (
            <div key={topic.title} className="topic-track" style={{ '--index': index }}>
              <InfoCard {...topic} className="topic-card" />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function App() {
  return (
    <>
      <header className="site-header">
        <nav aria-label="Main navigation">
          <a className="brand" href={import.meta.env.BASE_URL}><span className="brand-mark" aria-hidden="true">L</span>IndiLexiBot</a>
          <ChatLink />
        </nav>
      </header>
      <main>
        <section className="hero" aria-labelledby="hero-title">
          <div className="container hero-grid">
            <div>
              <span className="eyebrow hero-badge"><span aria-hidden="true" />Powered by RAG Technology</span>
              <h1 id="hero-title">Navigate Indian Law <em>with Confidence</em></h1>
              <p>Get instant, accurate answers about Consumer Rights, Traffic Laws, Property Rights, and more. Your AI legal assistant, available 24/7.</p>
              <ChatLink />
            </div>
            <img className="hero-image" src={art('Hero')} alt="Illustration of a person reading on a tablet" fetchPriority="high" />
          </div>
          <a className="scroll-cue" href="#comparison" aria-label="Explore how IndiLexiBot helps"><span /></a>
        </section>
        <section className="comparison section-space" id="comparison" aria-labelledby="comparison-title">
          <div className="container">
            <div className="section-heading">
              <h2 id="comparison-title">Legal Research Shouldn't <em>Be Overwhelming</em></h2>
              <p>Transform confusion into clarity with AI-powered legal guidance.</p>
            </div>
            <div className="comparison-grid">
              {comparison.map(({ title, Icon, image, mark, points }) => (
                <article className="comparison-card" key={title}>
                  <Artwork name={image} />
                  <div className="foreground">
                    <h3><IconTile Icon={Icon} />{title}</h3>
                    <ul>
                      {points.map((point) => <li key={point}><span aria-hidden="true">{mark}</span>{point}</li>)}
                    </ul>
                  </div>
                </article>
              ))}
              <Artwork name="Horizontal Arrow" className="comparison-arrow" />
            </div>
          </div>
        </section>
        <KnowledgeSection />
        <section className="process" aria-labelledby="process-title">
          <div className="container">
            <div className="section-heading">
              <span className="eyebrow">Simple Process</span>
              <h2 id="process-title">How It <em>Works</em></h2>
              <p>Get legal answers in three simple steps. No registration, no fees, no complexity.</p>
            </div>
            <ol className="process-grid">
              {steps.map(([title, body], index) => (
                <li className="process-card" key={title}>
                  <Artwork name={title} />
                  <div className="foreground">
                    <span className="step-number" aria-hidden="true">0{index + 1}</span>
                    <h3>{title}</h3><p>{body}</p>
                  </div>
                  {index < steps.length - 1 && <Artwork name="Horizontal Arrow" className="step-arrow" />}
                </li>
              ))}
            </ol>
          </div>
        </section>
        <section className="trust section-space" aria-labelledby="trust-title">
          <div className="container trust-grid">
            <div className="trust-intro">
              <Artwork name="Trust" />
              <div className="foreground">
                <IconTile className="trust-icon" Icon={Shield} />
                <h2 id="trust-title">Trust in <em>Every Answer</em></h2>
                <p>IndiLexiBot is built with accuracy and reliability at its core. Every response is generated using advanced AI with legal document retrieval.</p>
                <ChatLink />
                <small>Free to use • No registration required</small>
              </div>
            </div>
            <div className="trust-cards">
              {trust.map((item) => <InfoCard key={item.title} {...item} className="trust-card" />)}
            </div>
          </div>
        </section>
      </main>
      <footer className="site-footer">
        <div className="container">
          <div className="footer-row">
            <span className="copyright"><span className="brand-mark" aria-hidden="true">L</span>© {new Date().getFullYear()} IndiLexiBot. All rights reserved.</span>
            <nav aria-label="Footer navigation">
              <a href={chatUrl}>Start Chatting</a>
              <span>Privacy Policy</span>
              <span>Terms of Service</span>
            </nav>
          </div>
          <p className="disclaimer" id="disclaimer"><strong>Disclaimer:</strong> IndiLexiBot provides general legal information and is not a substitute for professional legal advice. For specific legal matters, please consult a qualified lawyer. Information provided is based on Indian law and may not be applicable to other jurisdictions.</p>
        </div>
      </footer>
    </>
  );
}

const isChat = window.location.pathname.replace(/\/$/, '') === chatUrl;
createRoot(document.getElementById('root')).render(isChat ? <ChatPage /> : <App />);
