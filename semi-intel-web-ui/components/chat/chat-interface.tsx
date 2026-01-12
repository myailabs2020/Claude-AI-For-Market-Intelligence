"use client";

import { useState, useRef, useEffect } from "react";
import { Send, Cpu, User, StopCircle } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { CitationSidebar } from "./citation-sidebar";
import { fetchFromAPI } from "@/lib/api-client";

interface Message {
  role: "user" | "assistant";
  content: string;
  tool_calls?: any[];
}

export function ChatInterface() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [activeToolCalls, setActiveToolCalls] = useState<any[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMsg: Message = { role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsLoading(true);

    try {
      // Call Phase 1 Backend
      const data = await fetchFromAPI("/api/v1/chat/message", {
        method: "POST",
        body: JSON.stringify({ 
            message: userMsg.content,
            // Pass conversation_id if you want persistence across refreshes
        }),
      });

      const aiMsg: Message = {
        role: "assistant",
        content: data.response,
        tool_calls: data.tool_calls
      };

      setMessages((prev) => [...prev, aiMsg]);
      
      // Update Sidebar with latest tools used in this turn
      if (data.tool_calls && data.tool_calls.length > 0) {
        setActiveToolCalls(data.tool_calls);
      }

    } catch (error) {
      console.error(error);
      setMessages((prev) => [
        ...prev, 
        { role: "assistant", content: "⚠️ Error connecting to Intelligence Platform." }
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-64px)] overflow-hidden bg-white">
      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-gray-400">
              <Cpu className="w-16 h-16 mb-4 opacity-20" />
              <p>Select a capability or start typing to query the market.</p>
            </div>
          )}
          
          {messages.map((m, idx) => (
            <div key={idx} className={`flex gap-4 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              
              {/* Assistant Icon */}
              {m.role === 'assistant' && (
                <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center shrink-0">
                  <Cpu className="w-5 h-5 text-brand-600" />
                </div>
              )}

              <div className={`max-w-[80%] rounded-2xl px-5 py-3 ${
                m.role === 'user' 
                  ? 'bg-brand-600 text-white rounded-br-none' 
                  : 'bg-gray-100 text-gray-800 rounded-bl-none prose prose-sm max-w-none'
              }`}>
                 {m.role === 'user' ? (
                   <p>{m.content}</p>
                 ) : (
                   <ReactMarkdown>{m.content}</ReactMarkdown>
                 )}
              </div>

              {/* User Icon */}
              {m.role === 'user' && (
                <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center shrink-0">
                  <User className="w-5 h-5 text-gray-600" />
                </div>
              )}
            </div>
          ))}
          
          {isLoading && (
            <div className="flex gap-4">
              <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center">
                <Cpu className="w-5 h-5 text-brand-600 animate-pulse" />
              </div>
              <div className="bg-gray-50 px-5 py-3 rounded-2xl rounded-bl-none flex items-center gap-2">
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce delay-75" />
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce delay-150" />
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div className="p-4 border-t border-gray-200 bg-white">
          <form onSubmit={handleSubmit} className="flex gap-2 max-w-4xl mx-auto">
            <input
              className="flex-1 border border-gray-300 rounded-lg px-4 py-3 focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all shadow-sm"
              placeholder="Ask about yield rates, datasheets, or market trends..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isLoading}
            />
            <button 
              type="submit" 
              disabled={isLoading || !input.trim()}
              className="bg-brand-600 text-white px-6 py-3 rounded-lg hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors font-medium flex items-center gap-2"
            >
              {isLoading ? <StopCircle className="w-4 h-4" /> : <Send className="w-4 h-4" />}
              Send
            </button>
          </form>
          <div className="text-center mt-2">
             <span className="text-xs text-gray-400">
               Protected: All queries are audited. Internal data only.
             </span>
          </div>
        </div>
      </div>

      {/* Sidebar - Shows Citations for the CURRENT/LATEST interaction */}
      <CitationSidebar toolCalls={activeToolCalls} className="hidden lg:block" />
    </div>
  );
}