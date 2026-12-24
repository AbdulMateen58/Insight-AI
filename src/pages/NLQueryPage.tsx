import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  MessageSquare,
  Sparkles,
  Database,
  RotateCcw,
  ShieldCheck,
  Cpu,
  Layers,
} from 'lucide-react';
import { useDatasetContext } from '../context/useDatasetContext';
import { api, parseApiError } from '../services/api';
import type { FormattedError } from '../services/api';
import type {
  ChatMessage,
  AIStatusResponse,
} from '../types/api';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { StateEmpty } from '../components/common/StateEmpty';
import { StateError } from '../components/common/StateError';
import { ChatMessageItem } from '../components/nlq/ChatMessageItem';
import { SuggestedQuestionsBar } from '../components/nlq/SuggestedQuestionsBar';
import { ChatInput } from '../components/nlq/ChatInput';

export const NLQueryPage: React.FC = () => {
  const navigate = useNavigate();
  const { activeDataset, setActiveDataset, datasets, isLoadingDatasets } = useDatasetContext();
  const currentDataset = activeDataset || (datasets.length > 0 ? datasets[0] : null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [isLoadingQuery, setIsLoadingQuery] = useState<boolean>(false);
  const [error, setError] = useState<FormattedError | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll chat to latest message
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoadingQuery]);

  // Fetch AI engine status on mount
  useEffect(() => {
    let isMounted = true;
    api
      .getAIStatus()
      .then((status) => {
        if (isMounted) setAiStatus(status);
      })
      .catch(() => {
        // Fallback default
        if (isMounted) {
          setAiStatus({
            provider: 'mock',
            is_external: false,
            model_name: 'deterministic-rules',
            is_active: true,
          });
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  // Fetch suggestions when dataset changes
  useEffect(() => {
    if (!currentDataset?.id) {
      return;
    }

    let isMounted = true;
    api
      .getQuerySuggestions(currentDataset.id)
      .then((res) => {
        if (isMounted) setSuggestions(res.suggestions);
      })
      .catch(() => {
        if (isMounted) setSuggestions([]);
      });

    return () => {
      isMounted = false;
    };
  }, [currentDataset?.id]);

  const handleSendQuestion = async (question: string) => {
    if (!currentDataset?.id || isLoadingQuery) return;

    setError(null);
    const userMessageId = `user-${Date.now()}`;
    const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    const userMessage: ChatMessage = {
      id: userMessageId,
      role: 'user',
      content: question,
      timestamp,
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoadingQuery(true);

    try {
      const response = await api.sendNLQuery(currentDataset.id, { question });

      const assistantMessage: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        content: response.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        response,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      const parsedErr = parseApiError(err);
      setError(parsedErr);

      const errorMessage: ChatMessage = {
        id: `err-${Date.now()}`,
        role: 'assistant',
        content: `I encountered an issue processing that query: ${parsedErr.message}. Please try again or rephrase your question.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsLoadingQuery(false);
    }
  };

  const handleClearHistory = () => {
    setMessages([]);
    setError(null);
  };

  // Zero Datasets Empty State
  if (!isLoadingDatasets && (!datasets || datasets.length === 0)) {
    return (
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Natural-Language Data Analyst
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Ask plain English questions and receive verified computations, statistics, and charts.
            </p>
          </div>
          <Badge variant="indigo" size="md">Phase 5</Badge>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-8 shadow-xs">
          <StateEmpty
            icon={<MessageSquare className="w-8 h-8 text-indigo-500" />}
            title="No Datasets Available for Analysis"
            description="Upload a CSV or Excel dataset to begin asking natural-language analytical questions. InsightAI will compute accurate answers using safe, read-only DuckDB SQL."
            actionLabel="Go to Dataset Management"
            onAction={() => navigate('/datasets')}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 flex flex-col h-[calc(100vh-8rem)]">
      {/* Top Bar Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-3 border-b border-slate-200 shrink-0">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Natural-Language Data Analyst
            </h1>
            <Badge variant="indigo" size="md">Phase 5</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Grounded analytical question answering powered by DuckDB SQL on Parquet stores.
          </p>
        </div>

        {/* Engine Status Badge & Actions */}
        <div className="flex items-center gap-2">
          {aiStatus && (
            <Badge
              variant={aiStatus.is_external ? 'success' : 'neutral'}
              size="sm"
            >
              <span className="flex items-center gap-1.5">
                {aiStatus.is_external ? <Sparkles className="w-3 h-3 text-emerald-600" /> : <Cpu className="w-3 h-3 text-slate-500" />}
                <span>
                  {aiStatus.is_external
                    ? `AI-Assisted (${aiStatus.provider})`
                    : 'Deterministic Engine (Offline)'}
                </span>
              </span>
            </Badge>
          )}

          {messages.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              onClick={handleClearHistory}
              icon={<RotateCcw className="w-3.5 h-3.5" />}
            >
              Reset Conversation
            </Button>
          )}
        </div>
      </div>

      {/* Dataset Selection Pills */}
      {datasets && datasets.length > 1 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-1 shrink-0">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide shrink-0">
            Active Dataset:
          </span>
          {datasets.map((d) => {
            const isSelected = currentDataset?.id === d.id;
            return (
              <button
                key={d.id}
                onClick={() => {
                  setActiveDataset(d);
                  handleClearHistory();
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-150 flex items-center gap-2 shrink-0 ${
                  isSelected
                    ? 'bg-indigo-600 text-white shadow-xs'
                    : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
                }`}
              >
                <Database className="w-3.5 h-3.5" />
                <span className="truncate max-w-[140px]">{d.name}</span>
                <span className="opacity-75 font-mono text-[10px]">
                  ({d.row_count.toLocaleString()} rows)
                </span>
              </button>
            );
          })}
        </div>
      )}

      {/* Main Chat Workspace Container */}
      <div className="flex-1 bg-slate-50/60 border border-slate-200 rounded-2xl p-4 sm:p-6 overflow-y-auto flex flex-col justify-between shadow-2xs space-y-4">
        {/* Messages List */}
        <div className="flex-1 space-y-4">
          {messages.length === 0 ? (
            /* Welcome / Initial Guidance State */
            <div className="max-w-2xl mx-auto my-auto text-center py-10 space-y-6">
              <div className="w-14 h-14 bg-gradient-to-tr from-indigo-500 to-violet-600 rounded-2xl flex items-center justify-center text-white mx-auto shadow-md">
                <Sparkles className="w-7 h-7" />
              </div>

              <div className="space-y-2">
                <h3 className="text-lg font-bold text-slate-900">
                  Ask InsightAI Analyst about '{currentDataset?.name}'
                </h3>
                <p className="text-sm text-slate-600 max-w-lg mx-auto leading-relaxed">
                  Ask questions in plain English. Every numeric answer is computed directly
                  from the verified Parquet store via safe, read-only DuckDB SQL.
                </p>
              </div>

              {/* Privacy and Architecture Guarantee Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-left pt-2">
                <div className="bg-white border border-slate-200 rounded-xl p-3 shadow-2xs space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                    <ShieldCheck className="w-4 h-4 text-emerald-600" />
                    <span>Privacy Guard</span>
                  </div>
                  <p className="text-[11px] text-slate-500 leading-tight">
                    Zero raw data rows are ever sent to external AI providers.
                  </p>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-3 shadow-2xs space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                    <Cpu className="w-4 h-4 text-indigo-600" />
                    <span>Tested Calculations</span>
                  </div>
                  <p className="text-[11px] text-slate-500 leading-tight">
                    All numbers, aggregations, and charts are verified by DuckDB.
                  </p>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-3 shadow-2xs space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                    <Layers className="w-4 h-4 text-violet-600" />
                    <span>Transparent Audit</span>
                  </div>
                  <p className="text-[11px] text-slate-500 leading-tight">
                    Inspect the exact SQL query executed for every response.
                  </p>
                </div>
              </div>

              {/* Dynamic Suggestions for Current Dataset */}
              {suggestions.length > 0 && (
                <div className="pt-4 text-left">
                  <SuggestedQuestionsBar
                    suggestions={suggestions}
                    onSelect={handleSendQuestion}
                    isLoading={isLoadingQuery}
                  />
                </div>
              )}
            </div>
          ) : (
            /* Render Message History */
            <div className="space-y-4">
              {messages.map((msg) => (
                <ChatMessageItem
                  key={msg.id}
                  message={msg}
                  onSelectSuggestion={handleSendQuestion}
                />
              ))}

              {/* Loading Indicator when query is executing */}
              {isLoadingQuery && (
                <div className="flex gap-3 items-center text-slate-500 text-xs py-3 pl-2 animate-pulse">
                  <div className="w-7 h-7 rounded-full bg-indigo-100 text-indigo-600 flex items-center justify-center">
                    <Sparkles className="w-3.5 h-3.5 animate-spin" />
                  </div>
                  <span className="font-medium">
                    Consulting analytical planner and executing DuckDB calculations...
                  </span>
                </div>
              )}

              {error && (
                <div className="my-2">
                  <StateError
                    title="Calculation Error"
                    message={error.message}
                    onRetry={() => {
                      if (messages.length > 0) {
                        const lastUser = [...messages].reverse().find((m) => m.role === 'user');
                        if (lastUser) handleSendQuestion(lastUser.content);
                      }
                    }}
                  />
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Bottom Input Area */}
        <div className="shrink-0 pt-2 border-t border-slate-200/80 space-y-3">
          {/* Quick Suggestions Strip if messages exist */}
          {messages.length > 0 && suggestions.length > 0 && (
            <div className="overflow-x-auto pb-1">
              <SuggestedQuestionsBar
                suggestions={suggestions}
                onSelect={handleSendQuestion}
                isLoading={isLoadingQuery}
              />
            </div>
          )}

          <ChatInput
            onSend={handleSendQuestion}
            isLoading={isLoadingQuery}
            placeholder={`Ask a question about ${currentDataset?.name} (e.g., "What are the main trends?", "Show monthly revenue")...`}
          />
        </div>
      </div>
    </div>
  );
};
