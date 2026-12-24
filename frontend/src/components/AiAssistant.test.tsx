import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as chat from "../api/chat";
import { AiAssistant } from "./AiAssistant";

describe("AiAssistant", () => {
  afterEach(() => vi.restoreAllMocks());

  it("renders the unavailable state without enabling chat", async () => {
    vi.spyOn(chat, "aiStatus").mockResolvedValue({
      status: "UNAVAILABLE",
      provider: "ollama",
      model: "qwen2.5:1.5b",
      streaming_enabled: false,
    });
    render(<AiAssistant onUnauthorized={vi.fn()} token="token" />);
    expect(await screen.findByText("UNAVAILABLE")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });

  it("streams text in temporary conversation state and clears it", async () => {
    vi.spyOn(chat, "aiStatus").mockResolvedValue({
      status: "AVAILABLE",
      provider: "mock",
      model: "qwen2.5:1.5b",
      streaming_enabled: true,
    });
    vi.spyOn(chat, "stream").mockImplementation(async (_token, _message, onEvent) => {
      onEvent("token", { text: "Mock " });
      onEvent("token", { text: "answer" });
    });
    render(<AiAssistant onUnauthorized={vi.fn()} token="token" />);
    await screen.findByText("AVAILABLE");
    fireEvent.change(screen.getByLabelText("Ask a general question"), {
      target: { value: "Explain AI" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText("Mock answer")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear conversation" }));
    await waitFor(() => expect(screen.queryByText("Mock answer")).not.toBeInTheDocument());
    expect(screen.getByText(/Company knowledge and business actions/)).toBeInTheDocument();
  });
});
