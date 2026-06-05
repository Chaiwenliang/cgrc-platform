import { FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, type AssistantChatResponse } from "../api/client";
import { useAppContext } from "../context";

type ChatMessage = { role: "user" | "assistant"; text: string; meta?: string };

export function AssistantPanel() {
  const { appId, operatorProfile, metaLoading } = useAppContext();
  const canUse = Boolean(operatorProfile?.permission_flags.use_assistant);
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [disclaimer, setDisclaimer] = useState("");
  const [llmConfigured, setLlmConfigured] = useState<boolean | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open || !canUse) return;
    api
      .getAssistantCapabilities(appId || undefined)
      .then((c) => {
        setDisclaimer(c.disclaimer);
        setLlmConfigured(c.llm_configured);
      })
      .catch(() => {
        setDisclaimer("");
        setLlmConfigured(null);
      });
  }, [open, canUse, appId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  if (!canUse || metaLoading) return null;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || !appId || loading) return;
    setInput("");
    setError(null);
    setMessages((m) => [...m, { role: "user", text }]);
    setLoading(true);
    try {
      const resp: AssistantChatResponse = await api.assistantChat({
        app_id: appId,
        message: text,
        session_id: sessionId,
      });
      setSessionId(resp.session_id);
      const meta =
        resp.tools_used.length > 0
          ? `数据来源：${resp.sources.map((s) => s.label || s.tool).join("、")} · ${resp.mode === "llm" ? "模型" : "离线"}`
          : undefined;
      setMessages((m) => [...m, { role: "assistant", text: resp.reply, meta }]);
      if (resp.disclaimer) setDisclaimer(resp.disclaimer);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      setError(msg);
      setMessages((m) => [...m, { role: "assistant", text: `请求失败：${msg}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className="assistant-fab"
        aria-label="打开治理助手"
        onClick={() => setOpen((v) => !v)}
      >
        助手
      </button>
      {open ? (
        <div className="assistant-panel" role="dialog" aria-label="治理助手">
          <header className="assistant-header">
            <div>
              <strong>治理助手</strong>
              <p className="muted small">只读咨询 · 不代执行操作</p>
            </div>
            <button type="button" className="assistant-close" onClick={() => setOpen(false)}>
              关闭
            </button>
          </header>
          <div className="assistant-app muted small">当前 App：{appId || "未选择"}</div>
          {llmConfigured === false && appId ? (
            <p className="muted small assistant-hint">
              当前为离线汇总模式。启用 LLM 请前往
              <Link to="/models" className="text-link">
                模型配置
              </Link>
              「治理助手」槽位。
            </p>
          ) : null}
          <div className="assistant-messages">
            {messages.length === 0 ? (
              <p className="muted small assistant-hint">
                可问：业务看板指标、内容链路、操作日志、治理标准等。回复仅含分析与操作步骤，请在管理台自行执行。
              </p>
            ) : null}
            {messages.map((m, i) => (
              <div key={i} className={m.role === "user" ? "assistant-bubble user" : "assistant-bubble bot"}>
                <pre className="assistant-text">{m.text}</pre>
                {m.meta ? <span className="assistant-meta muted small">{m.meta}</span> : null}
              </div>
            ))}
            {loading ? <p className="muted small">正在查询与分析…</p> : null}
            <div ref={bottomRef} />
          </div>
          {error ? <div className="assistant-error muted small">{error}</div> : null}
          {disclaimer ? <p className="assistant-disclaimer muted small">{disclaimer}</p> : null}
          <form className="assistant-form" onSubmit={onSubmit}>
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={appId ? "输入问题…" : "请先在顶部选择 App"}
              rows={2}
              disabled={!appId || loading}
            />
            <button type="submit" disabled={!appId || loading || !input.trim()}>
              发送
            </button>
          </form>
        </div>
      ) : null}
    </>
  );
}
