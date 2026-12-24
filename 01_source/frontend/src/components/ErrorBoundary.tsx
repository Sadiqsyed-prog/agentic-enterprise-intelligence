import { Component, ReactNode } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, message: error.message || "Unexpected rendering failure" };
  }

  componentDidCatch(): void {
    // Error UI captures fallback cleanly without emitting sensitive client state
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-dvh bg-[#F7F5F0] flex items-center justify-center p-6">
          <div className="surface-card rounded-2xl max-w-md w-full p-6 text-center space-y-4">
            <div className="w-11 h-11 rounded-2xl bg-[#FDF0EF] border border-[#F2C4C0] flex items-center justify-center mx-auto">
              <AlertTriangle className="w-5 h-5 text-[#991B1B]" />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#181A18]">Workspace view encountered an issue</h2>
              <p className="text-xs text-[#57544D] mt-1">{this.state.message}</p>
            </div>
            <button
              type="button"
              onClick={() => this.setState({ hasError: false, message: "" })}
              className="px-4 py-2 rounded-xl bg-[#0E5A52] hover:bg-[#0A4640] text-white text-xs font-semibold inline-flex items-center gap-1.5"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reload View
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
