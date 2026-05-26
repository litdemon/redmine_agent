import React, { useState, useRef, useEffect } from 'react';
import { Send, Bot, User, Loader2, AlertTriangle, XCircle, Copy, Check } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  status?: string;
}

interface AgentMeta {
  intent?: string;
  skill_names?: string[];
  tools?: string[];
}

interface ConfigStatus {
  ok: boolean;
  missing: Record<string, string>;
  provider: string;
  model: string;
  redmine_url: string;
}

type Severity = 'ok' | 'warn' | 'critical';

const LLM_KEY_VARS = new Set(['GEMINI_API_KEY', 'ANTHROPIC_API_KEY', 'LLM_PROVIDER', 'LLM_MODEL']);
const REDMINE_VARS = new Set(['REDMINE_URL', 'REDMINE_API_KEY']);

function getSeverity(status: ConfigStatus | null): Severity {
  if (!status || status.ok) return 'ok';
  const missingKeys = Object.keys(status.missing);
  const llmMissing = missingKeys.some((k) => LLM_KEY_VARS.has(k));
  const redmineMissing = missingKeys.some((k) => REDMINE_VARS.has(k));
  if (llmMissing || redmineMissing) return 'critical';
  return 'warn';
}

const ENV_TEMPLATE = `# LLM Configuration
LLM_PROVIDER=google
LLM_MODEL=gemini-2.0-flash
GEMINI_API_KEY=your_gemini_api_key_here

# Redmine Configuration
REDMINE_URL=http://localhost:3000
REDMINE_API_KEY=your_redmine_api_key_here

# Optional
SERVER_PORT=5000
REPORT_PROJECT_IDS=2`;

function SetupModal({ status }: { status: ConfigStatus }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(ENV_TEMPLATE);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full max-h-[90vh] overflow-y-auto">
        <div className="p-6 border-b">
          <div className="flex items-center gap-3">
            <div className="bg-red-100 p-2 rounded-lg">
              <XCircle className="w-6 h-6 text-red-600" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-gray-900">설정이 필요합니다</h2>
              <p className="text-sm text-gray-500">에이전트를 시작하려면 아래 설정을 완료하세요.</p>
            </div>
          </div>
        </div>

        <div className="p-6 space-y-5">
          {/* 누락 항목 목록 */}
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-2">누락된 설정</h3>
            <ul className="space-y-2">
              {Object.entries(status.missing).map(([key, desc]) => (
                <li key={key} className="flex items-start gap-2 text-sm">
                  <XCircle className="w-4 h-4 text-red-400 mt-0.5 shrink-0" />
                  <div>
                    <span className="font-mono font-medium text-gray-800">{key}</span>
                    <span className="text-gray-500 ml-1">— {desc}</span>
                  </div>
                </li>
              ))}
            </ul>
          </div>

          {/* API 키 발급처 */}
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-2">API 키 발급</h3>
            <ul className="space-y-1.5 text-sm">
              <li>
                <span className="font-medium">Google Gemini: </span>
                <a
                  href="https://aistudio.google.com/apikey"
                  target="_blank"
                  rel="noreferrer"
                  className="text-blue-600 hover:underline"
                >
                  aistudio.google.com/apikey
                </a>
              </li>
              <li>
                <span className="font-medium">Redmine API 키: </span>
                <span className="text-gray-600">Redmine → 내 계정 → API 액세스 키</span>
              </li>
            </ul>
          </div>

          {/* .env 템플릿 */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-semibold text-gray-700">.env 파일 템플릿</h3>
              <button
                onClick={handleCopy}
                className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700 transition-colors"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? '복사됨' : '복사'}
              </button>
            </div>
            <pre className="bg-gray-900 text-gray-100 text-xs p-4 rounded-lg overflow-x-auto leading-relaxed">
              {ENV_TEMPLATE}
            </pre>
          </div>

          <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-700">
            설정 완료 후 서버를 재시작하세요: <code className="font-mono">python app.py --mode server</code>
          </div>
        </div>
      </div>
    </div>
  );
}

function WarnBanner({ missing }: { missing: Record<string, string> }) {
  const [dismissed, setDismissed] = useState(false);
  if (dismissed) return null;
  return (
    <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 flex items-center gap-2 text-sm text-amber-800">
      <AlertTriangle className="w-4 h-4 shrink-0 text-amber-500" />
      <span>
        일부 설정 누락: {Object.keys(missing).join(', ')} — 일부 기능이 제한될 수 있습니다.
      </span>
      <button
        onClick={() => setDismissed(true)}
        className="ml-auto text-amber-500 hover:text-amber-700 text-xs underline"
      >
        닫기
      </button>
    </div>
  );
}

function parseLeadingMeta(content: string): { meta: AgentMeta; rest: string } {
  const meta: AgentMeta = {};
  let rest = content;

  while (rest.trimStart().startsWith('{')) {
    const start = rest.indexOf('{');
    let depth = 0;
    let end = -1;
    for (let i = start; i < rest.length; i++) {
      if (rest[i] === '{') depth++;
      else if (rest[i] === '}') {
        depth--;
        if (depth === 0) { end = i; break; }
      }
    }
    if (end === -1) break;
    try {
      const obj = JSON.parse(rest.slice(start, end + 1));
      if (obj.intent) meta.intent = obj.intent;
      if (obj.skill_names) meta.skill_names = obj.skill_names;
      if (obj.tools) meta.tools = obj.tools;
      rest = rest.slice(end + 1);
    } catch {
      break;
    }
  }

  return { meta, rest: rest.trimStart() };
}

function Badge({ children, variant }: { children: string; variant: 'intent' | 'skill' | 'tool' }) {
  const styles = {
    intent: 'bg-blue-50 text-blue-600 border-blue-200',
    skill:  'bg-violet-50 text-violet-600 border-violet-200',
    tool:   'bg-emerald-50 text-emerald-600 border-emerald-200',
  };
  return (
    <span className={`inline-block px-1.5 py-px text-[10px] font-mono border rounded leading-tight ${styles[variant]}`}>
      {children}
    </span>
  );
}

function MetaBadges({ meta }: { meta: AgentMeta }) {
  if (!meta.intent && !meta.skill_names?.length && !meta.tools?.length) return null;
  return (
    <div className="flex flex-col gap-0.5 mb-2 pb-2 border-b border-gray-100 text-[11px] text-gray-400">
      {meta.intent && (
        <div className="flex items-center gap-1 flex-wrap">
          <span className="font-medium w-10 shrink-0">Intent:</span>
          <Badge variant="intent">{meta.intent}</Badge>
        </div>
      )}
      {!!meta.skill_names?.length && (
        <div className="flex items-center gap-1 flex-wrap">
          <span className="font-medium w-10 shrink-0">Skills:</span>
          {meta.skill_names.map((s) => <Badge key={s} variant="skill">{s}</Badge>)}
        </div>
      )}
      {!!meta.tools?.length && (
        <div className="flex items-center gap-1 flex-wrap">
          <span className="font-medium w-10 shrink-0">Tools:</span>
          {meta.tools.map((t) => <Badge key={t} variant="tool">{t}</Badge>)}
        </div>
      )}
    </div>
  );
}

function getSessionId(): string {
  let id = sessionStorage.getItem('agent_session_id');
  if (!id) {
    id = crypto.randomUUID();
    sessionStorage.setItem('agent_session_id', id);
  }
  return id;
}

function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [currentStatus, setCurrentStatus] = useState<string | null>(null);
  const [configStatus, setConfigStatus] = useState<ConfigStatus | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentStatus]);

  useEffect(() => {
    fetch('/api/config-status')
      .then((r) => r.json())
      .then((data: ConfigStatus) => setConfigStatus(data))
      .catch(() => setConfigStatus(null));
  }, []);

  const severity = getSeverity(configStatus);
  const isCritical = severity === 'critical';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading || isCritical) return;

    const userMessage: Message = { role: 'user', content: input };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);
    setCurrentStatus('Initializing...');

    const assistantMessage: Message = { role: 'assistant', content: '' };
    setMessages((prev) => [...prev, assistantMessage]);

    try {
      const response = await fetch('/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: input,
          history: messages.map((m) => ({ role: m.role, content: m.content })),
          session_id: getSessionId(),
        }),
      });

      if (!response.body) throw new Error('No response body');

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let accumulatedContent = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const dataStr = line.slice(6).trim();
            if (dataStr === '[DONE]') continue;

            try {
              const data = JSON.parse(dataStr);
              if (data.type === 'token') {
                accumulatedContent += data.content;
                setMessages((prev) => {
                  const newMessages = [...prev];
                  newMessages[newMessages.length - 1].content = accumulatedContent;
                  return newMessages;
                });
              } else if (data.type === 'status') {
                setCurrentStatus(data.content);
              } else if (data.type === 'error') {
                console.error('Agent Error:', data.content);
                setCurrentStatus(`Error: ${data.content}`);
              }
            } catch (e) {
              console.error('Error parsing SSE data:', dataStr, e);
            }
          }
        }
      }
    } catch (error) {
      console.error('Fetch Error:', error);
      setCurrentStatus('Connection failed');
    } finally {
      setIsLoading(false);
      setCurrentStatus(null);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-gray-50">
      {/* Setup Modal — 치명적 누락 시 */}
      {isCritical && configStatus && <SetupModal status={configStatus} />}

      {/* Header */}
      <header className="bg-white border-b px-6 py-4 flex items-center justify-between shadow-sm">
        <div className="flex items-center gap-2">
          <div className="bg-blue-600 p-2 rounded-lg">
            <Bot className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="font-bold text-xl text-gray-800">Redmine PM Agent</h1>
            <p className="text-xs text-gray-500 flex items-center gap-1">
              <span className={`w-2 h-2 rounded-full ${isCritical ? 'bg-red-500' : 'bg-green-500 animate-pulse'}`} />
              {isCritical ? 'Setup Required' : 'Online & Ready'}
            </p>
          </div>
        </div>
      </header>

      {/* Warning Banner — 경고성 누락 시 */}
      {severity === 'warn' && configStatus && <WarnBanner missing={configStatus.missing} />}

      {/* Chat Area */}
      <main className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center space-y-4 opacity-60">
            <Bot className="w-16 h-16 text-gray-300" />
            <h2 className="text-2xl font-semibold text-gray-600">How can I help you today?</h2>
            <p className="max-w-md text-gray-500">Redmine PM Agent — 이슈 조회, 생성, 업데이트를 자연어로 처리합니다.</p>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`flex gap-3 max-w-[80%] ${
                msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'
              }`}
            >
              <div className={`p-2 rounded-full h-fit ${
                msg.role === 'user' ? 'bg-blue-100' : 'bg-gray-100'
              }`}>
                {msg.role === 'user' ? (
                  <User className="w-5 h-5 text-blue-600" />
                ) : (
                  <Bot className="w-5 h-5 text-gray-600" />
                )}
              </div>
              <div
                className={`px-4 py-3 rounded-2xl shadow-sm ${
                  msg.role === 'user'
                    ? 'bg-blue-600 text-white rounded-tr-none'
                    : 'bg-white border text-gray-800 rounded-tl-none'
                }`}
              >
                {msg.role === 'user' ? (
                  <div className="whitespace-pre-wrap leading-relaxed">
                    {msg.content}
                  </div>
                ) : (() => {
                  const { meta, rest } = parseLeadingMeta(msg.content);
                  return (
                    <>
                      <MetaBadges meta={meta} />
                      <div className="prose prose-sm max-w-none prose-pre:bg-gray-900 prose-pre:text-gray-100 prose-code:bg-gray-100 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-sm prose-code:before:content-none prose-code:after:content-none prose-pre:prose-code:bg-transparent prose-pre:prose-code:p-0">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {rest || (isLoading && idx === messages.length - 1 ? '...' : '')}
                        </ReactMarkdown>
                      </div>
                    </>
                  );
                })()}
                {msg.role === 'assistant' && idx === messages.length - 1 && currentStatus && (
                  <div className="mt-2 text-xs font-medium text-blue-400 italic flex items-center gap-1">
                    <Loader2 className="w-3 h-3 animate-spin" />
                    {currentStatus}
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </main>

      {/* Input Area */}
      <footer className="bg-white border-t p-4 md:p-6">
        <form onSubmit={handleSubmit} className="max-w-4xl mx-auto flex gap-4">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isLoading || isCritical}
            placeholder={isCritical ? '설정을 완료한 후 사용하세요...' : 'Redmine 이슈를 조회하거나 관리해보세요...'}
            className="flex-1 bg-gray-100 border-none rounded-xl px-4 py-3 focus:ring-2 focus:ring-blue-500 focus:bg-white transition-all outline-none disabled:cursor-not-allowed disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={isLoading || !input.trim() || isCritical}
            className="bg-blue-600 text-white p-3 rounded-xl hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors shadow-md shadow-blue-200"
          >
            <Send className="w-5 h-5" />
          </button>
        </form>
        <p className="text-center text-[10px] text-gray-400 mt-4">
          Redmine PM Agent · powered by LangGraph
        </p>
      </footer>
    </div>
  );
}

export default App;
