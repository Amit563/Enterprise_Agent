import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import { ApiError } from "../api/client";
import * as chat from "../api/chat";

type Message = { id: string; role: "assistant" | "user"; content: string };

const welcome: Message = {
  id: "welcome",
  role: "assistant",
  content:
    "Hello! I am Company AI. I can help with general questions. Company knowledge and business actions will be available in future updates.",
};
const suggestions = [
  "What is artificial intelligence?",
  "What is machine learning?",
  "Explain Python programming.",
  "How can I write a professional email?",
  "What is the difference between AI and ML?",
];

export function AiAssistant({
  token,
  onUnauthorized,
}: {
  token: string;
  onUnauthorized: () => void;
}) {
  const [messages, setMessages] = useState<Message[]>([welcome]);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState<chat.AiStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const identity = useRef(token);

  useEffect(() => {
    identity.current = token;
    setMessages([welcome]);
    setInput("");
    setError(null);
    controller.current?.abort();
    void chat
      .aiStatus(token)
      .then(setStatus)
      .catch((reason) => {
        if (reason instanceof ApiError && reason.status === 401) onUnauthorized();
        else
          setStatus({
            status: "UNAVAILABLE",
            provider: "ollama",
            model: "qwen2.5:1.5b",
            streaming_enabled: false,
          });
      });
    return () => controller.current?.abort();
  }, [onUnauthorized, token]);

  function clear() {
    controller.current?.abort();
    setStreaming(false);
    setMessages([welcome]);
    setError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = input.trim();
    if (!message || streaming || status?.status !== "AVAILABLE") return;
    const assistantId = crypto.randomUUID();
    const requestToken = token;
    controller.current = new AbortController();
    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: "user", content: message },
      { id: assistantId, role: "assistant", content: "" },
    ]);
    setInput("");
    setError(null);
    setStreaming(true);
    try {
      await chat.stream(
        token,
        message,
        (eventName, payload) => {
          if (identity.current !== requestToken) return;
          if (eventName === "token" && typeof payload.text === "string") {
            setMessages((current) =>
              current.map((item) =>
                item.id === assistantId ? { ...item, content: item.content + payload.text } : item,
              ),
            );
          }
          if (eventName === "error")
            setError(
              typeof payload.detail === "string"
                ? payload.detail
                : "The AI assistant is temporarily unavailable. Please try again later.",
            );
        },
        controller.current.signal,
      );
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === "AbortError")) {
        if (reason instanceof ApiError && reason.status === 401) onUnauthorized();
        else
          setError(
            reason instanceof Error
              ? reason.message
              : "The AI assistant is temporarily unavailable. Please try again later.",
          );
      }
    } finally {
      if (identity.current === requestToken) setStreaming(false);
      controller.current = null;
    }
  }

  const available = status?.status === "AVAILABLE";
  return (
    <section className="assistant" aria-label="AI Assistant">
      <div className="assistant-status">
        <div>
          <h2>Local Model: {status?.status ?? "Checking"}</h2>
          <p>Model: {status?.model ?? "Configured local model"}</p>
        </div>
        <span className={`assistant-status-${(status?.status ?? "checking").toLowerCase()}`}>
          {status?.status ?? "CHECKING"}
        </span>
      </div>
      <p className="assistant-notice">
        Company AI does not have access to employee records, salaries, leave balances, tickets,
        policies, or business actions.
      </p>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <div className="chat-transcript" aria-live="polite" aria-label="Conversation">
        {messages.map((message) => (
          <article className={`chat-message chat-message-${message.role}`} key={message.id}>
            <strong>{message.role === "assistant" ? "AI" : "You"}</strong>
            <p>{message.content || (streaming ? "Generating…" : "")}</p>
          </article>
        ))}
      </div>
      <div className="suggestions" aria-label="Suggested questions">
        {suggestions.map((suggestion) => (
          <button
            disabled={streaming || !available}
            key={suggestion}
            onClick={() => setInput(suggestion)}
            type="button"
          >
            {suggestion}
          </button>
        ))}
      </div>
      <form className="chat-form" onSubmit={submit}>
        <label>
          Ask a general question
          <textarea
            maxLength={4000}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Type a message…"
            value={input}
          />
        </label>
        <div>
          <button disabled={!available || streaming || !input.trim()} type="submit">
            Send
          </button>
          <button
            className="secondary"
            disabled={!streaming}
            onClick={() => controller.current?.abort()}
            type="button"
          >
            Stop
          </button>
          <button className="secondary" onClick={clear} type="button">
            Clear conversation
          </button>
        </div>
      </form>
    </section>
  );
}
