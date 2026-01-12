import { FileText, Database, Server, CheckCircle2 } from "lucide-react";

interface ToolCall {
  name: string;
  args: any;
}

interface CitationSidebarProps {
  toolCalls: ToolCall[];
  className?: string;
}

export function CitationSidebar({ toolCalls, className }: CitationSidebarProps) {
  if (!toolCalls || toolCalls.length === 0) {
    return (
      <div className={`w-80 border-l border-gray-200 bg-gray-50 p-4 ${className}`}>
        <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-4">
          Intelligence Sources
        </h3>
        <p className="text-xs text-gray-400 italic">
          No external tools accessed yet.
        </p>
      </div>
    );
  }

  return (
    <div className={`w-80 border-l border-gray-200 bg-gray-50 p-4 flex flex-col h-full overflow-y-auto ${className}`}>
      <h3 className="text-sm font-semibold text-gray-700 uppercase tracking-wider mb-4 flex items-center gap-2">
        <Server className="w-4 h-4" />
        Active References
      </h3>

      <div className="space-y-3">
        {toolCalls.map((tool, idx) => (
          <div key={idx} className="bg-white p-3 rounded-lg border border-gray-200 shadow-sm text-sm">
            <div className="flex items-center gap-2 mb-2 border-b border-gray-100 pb-2">
              {tool.name.includes("drive") || tool.name.includes("file") ? (
                <FileText className="w-4 h-4 text-blue-600" />
              ) : tool.name.includes("knowledge") || tool.name.includes("rag") ? (
                <Database className="w-4 h-4 text-purple-600" />
              ) : (
                <CheckCircle2 className="w-4 h-4 text-green-600" />
              )}
              <span className="font-medium text-gray-900 truncate">
                {tool.name}
              </span>
            </div>
            
            <div className="text-xs text-gray-600 font-mono bg-gray-50 p-2 rounded">
              {/* Intelligent Argument Display */}
              {tool.name === "search_files" && (
                <span>Query: "{tool.args.query}"</span>
              )}
              {tool.name === "read_file_content" && (
                <span className="break-all">File ID: {tool.args.file_id}</span>
              )}
              {tool.name === "query_knowledge_base" && (
                <span>RAG Query: "{tool.args.query}"</span>
              )}
              {!["search_files", "read_file_content", "query_knowledge_base"].includes(tool.name) && (
                 <span>{JSON.stringify(tool.args).slice(0, 50)}...</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}