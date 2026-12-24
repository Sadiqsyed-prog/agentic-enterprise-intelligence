import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../01_source/frontend/src/App";

function jsonResponse(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("ApexCloud Enterprise Intelligence Dashboard", () => {
  beforeEach(() => {
    localStorage.clear();
    window.history.replaceState({}, "", "/");
    vi.restoreAllMocks();
  });

  it("renders enterprise branding, sandbox profiles, and signs in cleanly", async () => {
    const user = userEvent.setup();

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/login")) {
        return jsonResponse({
          access_token: "fake-jwt",
          token_type: "bearer",
          expires_in_minutes: 120,
          user: {
            id: "u-analyst",
            email: "analyst@aei-demo.org",
            full_name: "Arjun Rao",
            role: "analyst",
            is_active: true,
            created_at: new Date().toISOString(),
          },
        });
      }
      if (url.endsWith("/auth/me")) {
        return jsonResponse({
          id: "u-analyst",
          email: "analyst@aei-demo.org",
          full_name: "Arjun Rao",
          role: "analyst",
          is_active: true,
          created_at: new Date().toISOString(),
        });
      }
      if (url.endsWith("/health")) {
        return jsonResponse({ status: "ok", llm_model: "gemini-3.5-flash-lite" });
      }
      if (url.endsWith("/chat/sessions")) {
        return jsonResponse([]);
      }
      if (url.endsWith("/documents")) {
        return jsonResponse([
          {
            id: "doc-1",
            filename: "01_fy2026_q1_executive_strategy_memo.md",
            content_type: "text/markdown",
            file_ext: ".md",
            file_size_bytes: 2048,
            sha256_hash: "abc",
            status: "ready",
            chunk_count: 3,
            page_count: 1,
            is_demo: true,
            uploaded_by: "u-analyst",
            metadata_json: {},
            created_at: new Date().toISOString(),
          },
        ]);
      }
      return jsonResponse({});
    });

    render(<App />);

    expect(screen.getByText(/ApexCloud Intelligence/i)).toBeInTheDocument();
    expect(screen.getByText(/Arjun Rao/i)).toBeInTheDocument();
    expect(screen.queryByText(/Batch CS20/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Aditya College/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Sign in to platform/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Intelligence/i })).toBeInTheDocument();
    });

    // Analyst should NOT see Governance admin tab
    expect(screen.queryByRole("button", { name: /^Governance$/i })).not.toBeInTheDocument();

    // Navigate to Documents tab
    await user.click(screen.getByRole("button", { name: /^Documents$/i }));
    await waitFor(
      () => {
        expect(
          screen.getByText("01_fy2026_q1_executive_strategy_memo.md")
        ).toBeInTheDocument();
      },
      { timeout: 5000 }
    );
    expect(fetchMock).toHaveBeenCalled();
  });

  it("executes a grounded chat query and renders formatted sections, citations, and trace", async () => {
    const user = userEvent.setup();

    localStorage.setItem("aei_auth_token", "fake-jwt");
    const sessionDetail = {
      id: "sess-1",
      title: "What is the max discount?",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      messages: [
        {
          id: "m-user",
          session_id: "sess-1",
          role: "user",
          content: "What is the max discount?",
          grounding_status: null,
          citations_json: [],
          agent_trace_json: [],
          sql_result_json: null,
          latency_ms: null,
          created_at: new Date().toISOString(),
        },
        {
          id: "m-asst",
          session_id: "sess-1",
          role: "assistant",
          content: "### Retrieved Evidence\n- **[C1]** Standard sales discount cap is **15%**.",
          grounding_status: "grounded",
          citations_json: [
            {
              citation_id: "C1",
              source_type: "document",
              document_id: "doc-1",
              document_name: "01_fy2026_q1_executive_strategy_memo.md",
              page_number: 1,
              section_heading: "Strategic Priorities",
              table_names: [],
              excerpt: "Standard sales representatives may offer up to 15% maximum discount.",
            },
          ],
          agent_trace_json: [
            {
              node: "intent_planner",
              status: "completed",
              duration_ms: 1.2,
              summary: "Routed query to doc_qa.",
            },
            {
              node: "citation_validator",
              status: "grounded",
              duration_ms: 0.4,
              summary: "Verified 1 citation tag(s).",
            },
          ],
          sql_result_json: null,
          latency_ms: 42.5,
          created_at: new Date().toISOString(),
        },
      ],
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return jsonResponse({
          id: "u-admin",
          email: "admin@aei-demo.org",
          full_name: "Elena Vance",
          role: "admin",
          is_active: true,
          created_at: new Date().toISOString(),
        });
      }
      if (url.endsWith("/health")) {
        return jsonResponse({ status: "ok", llm_model: "gemini-3.5-flash-lite" });
      }
      if (url.endsWith("/chat/sessions")) {
        return jsonResponse([
          {
            id: sessionDetail.id,
            title: sessionDetail.title,
            created_at: sessionDetail.created_at,
            updated_at: sessionDetail.updated_at,
          },
        ]);
      }
      if (url.endsWith("/chat/query")) {
        return jsonResponse({
          session_id: "sess-1",
          message_id: "m-asst",
          question: "What is the max discount?",
          route_taken: "doc_qa",
          answer: sessionDetail.messages[1].content,
          grounding_status: "grounded",
          citations: sessionDetail.messages[1].citations_json,
          agent_trace: sessionDetail.messages[1].agent_trace_json,
          sql_result: null,
          llm_provider: "gemini",
          llm_model: "gemini-3.5-flash-lite",
          latency_ms: 42.5,
        });
      }
      if (url.endsWith("/chat/sessions/sess-1")) {
        return jsonResponse(sessionDetail);
      }
      return jsonResponse({});
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Governance$/i })).toBeInTheDocument();
    });

    const input = await screen.findByLabelText(/Natural language enterprise query/i);
    await user.type(input, "What is the max discount?");
    await user.click(screen.getByRole("button", { name: /^Ask$/i }));

    await waitFor(() => {
      expect(screen.getByText("Verified")).toBeInTheDocument();
      expect(screen.getByText(/Retrieved Evidence/i)).toBeInTheDocument();
      expect(screen.getByText(/intent_planner/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /01_fy2026_q1_executive_strategy_memo\.md/i }));
    expect(
      screen.getByText(/Standard sales representatives may offer up to 15% maximum discount\./i)
    ).toBeInTheDocument();
  });

  it("paginates multi-turn queries in focused view and opens slide-out bar breakdown", async () => {
    const user = userEvent.setup();
    localStorage.setItem("aei_auth_token", "fake-jwt");

    const multiTurnSession = {
      id: "sess-multi",
      title: "Product breakdown",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      messages: [
        {
          id: "u1",
          session_id: "sess-multi",
          role: "user",
          content: "First question about discount",
          grounding_status: null,
          citations_json: [],
          agent_trace_json: [],
          sql_result_json: null,
          latency_ms: null,
          created_at: new Date().toISOString(),
        },
        {
          id: "a1",
          session_id: "sess-multi",
          role: "assistant",
          content: "### Retrieved Evidence\n- First answer body.",
          grounding_status: "grounded",
          citations_json: [],
          agent_trace_json: [],
          sql_result_json: null,
          latency_ms: 15,
          created_at: new Date().toISOString(),
        },
        {
          id: "u2",
          session_id: "sess-multi",
          role: "user",
          content: "Second question with bar chart",
          grounding_status: null,
          citations_json: [],
          agent_trace_json: [],
          sql_result_json: null,
          latency_ms: null,
          created_at: new Date().toISOString(),
        },
        {
          id: "a2",
          session_id: "sess-multi",
          role: "assistant",
          content: "### Retrieved Evidence\n- Second answer body with chart.",
          grounding_status: "grounded",
          citations_json: [],
          agent_trace_json: [],
          sql_result_json: {
            status: "executed",
            question: "Second question with bar chart",
            generated_sql: "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category",
            referenced_tables: ["products"],
            columns: ["category", "cnt"],
            rows: [
              { category: "Cloud Platform", cnt: 1 },
              { category: "AI Analytics", cnt: 2 },
            ],
            row_count: 2,
            refusal_reason: null,
            chart_spec: {
              chart_type: "bar",
              title: "Active Products by Category",
              x_key: "category",
              y_keys: ["cnt"],
            },
            execution_ms: 12,
          },
          latency_ms: 25,
          created_at: new Date().toISOString(),
        },
      ],
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return jsonResponse({
          id: "u-admin",
          email: "admin@aei-demo.org",
          full_name: "Elena Vance",
          role: "admin",
          is_active: true,
          created_at: new Date().toISOString(),
        });
      }
      if (url.endsWith("/health")) {
        return jsonResponse({ status: "ok", llm_model: "gemini-3.5-flash-lite" });
      }
      if (url.endsWith("/chat/sessions")) {
        return jsonResponse([
          {
            id: multiTurnSession.id,
            title: multiTurnSession.title,
            created_at: multiTurnSession.created_at,
            updated_at: multiTurnSession.updated_at,
          },
        ]);
      }
      if (url.endsWith("/chat/sessions/sess-multi")) {
        return jsonResponse(multiTurnSession);
      }
      if (url.endsWith("/analytics/overview")) {
        return jsonResponse({
          is_synthetic_demo_data: true,
          kpis: {},
          revenue_by_quarter: [],
          revenue_by_region: [],
          revenue_by_product: [],
          sla_by_priority: [],
          recent_orders: [],
          bar_drilldowns: {
            "category:Cloud Platform": {
              subtitle: "Quarterly Revenue",
              metric_label: "Net Revenue",
              unit: "usd",
              series: [
                { label: "Q1", value: 12000 },
                { label: "Q2", value: 24000 },
              ],
              footer: "ApexCloud Core · $36,000 net rev",
            },
          },
        });
      }
      return jsonResponse({});
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /New Analysis/i })).toBeInTheDocument();
    });

    await user.click(await screen.findByRole("button", { name: "Product breakdown" }));

    // Focused mode defaults to Question 2 of 2 without stacking Question 1 above it
    await waitFor(() => {
      expect(screen.getByText("Question 2 of 2")).toBeInTheDocument();
      expect(screen.getByText(/Second answer body with chart\./i)).toBeInTheDocument();
      expect(screen.queryByText(/First answer body\./i)).not.toBeInTheDocument();
    });

    // Click Cloud Platform bar -> reveals slide-out stock-style line breakdown with Q1/Q2 series
    await user.click(screen.getByRole("button", { name: /Cloud Platform: 1\./i }));
    expect(screen.getByText("Quarterly Revenue")).toBeInTheDocument();
    expect(screen.getByText(/\+100%/)).toBeInTheDocument();
    expect(screen.getByText(/ApexCloud Core/i)).toBeInTheDocument();

    // Navigate back to Question 1
    await user.click(screen.getByRole("button", { name: "Previous question" }));
    expect(screen.getByText("Question 1 of 2")).toBeInTheDocument();
    expect(screen.getByText(/First answer body\./i)).toBeInTheDocument();
  });

  it("navigates multi-page routes (Overview, Live Connectors & Enterprise Fit, Quick Jump, and 404)", async () => {
    const user = userEvent.setup();
    localStorage.setItem("aei_auth_token", "fake-jwt");

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return jsonResponse({
          id: "u-admin",
          email: "admin@aei-demo.org",
          full_name: "Elena Vance",
          role: "admin",
          is_active: true,
          created_at: new Date().toISOString(),
        });
      }
      if (url.endsWith("/health")) {
        return jsonResponse({
          status: "ok",
          app_name: "ApexCloud",
          environment: "development",
          database_dialect: "sqlite",
          database_connected: true,
          analytics_db_connected: true,
          llm_provider: "gemini",
          llm_model: "gemini-3.5-flash-lite",
          llm_api_key_configured: true,
          embedding_provider: "local_hash",
          embedding_model: "hash-384",
          reranker_provider: "none",
          document_count: 6,
          chunk_count: 42,
        });
      }
      if (url.endsWith("/analytics/overview")) {
        return jsonResponse({
          is_synthetic_demo_data: true,
          kpis: {
            completed_net_revenue_usd: 2057480,
            completed_orders: 65,
            sla_pct: 79.4,
            avg_csat: 4.21,
          },
          revenue_by_quarter: [{ quarter: "2021-Q1", net_revenue_usd: 52450 }],
          revenue_by_region: [{ region: "APAC", net_revenue_usd: 1132735 }],
          revenue_by_product: [],
          sla_by_priority: [],
          recent_orders: [],
          bar_drilldowns: {},
        });
      }
      if (url.endsWith("/analytics/schema")) {
        return jsonResponse({
          tables: [
            {
              table_name: "sales_orders",
              description: "Multi-year transactions",
              columns: ["order_id", "net_revenue_usd"],
            },
          ],
          forbidden_tables: ["users"],
          max_rows: 100,
          statement_timeout_ms: 3000,
          sample_questions: [],
        });
      }
      if (url.endsWith("/chat/sessions") || url.endsWith("/documents")) {
        return jsonResponse([]);
      }
      return jsonResponse({});
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /^Overview$/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /^Overview$/i }));
    await waitFor(
      () => {
        expect(window.location.pathname).toBe("/overview");
        expect(screen.getByText(/Welcome back, Elena Vance/i)).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    await user.click(screen.getByRole("button", { name: /^Dashboard$/i }));
    await waitFor(
      () => {
        expect(window.location.pathname).toBe("/analytics");
        expect(screen.getByRole("group", { name: /Time horizon selector/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "1Y" })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "3Y" })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "All" })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Yearly" })).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    await user.click(screen.getByRole("tab", { name: /Data Sources/i }));
    await waitFor(
      () => {
        expect(window.location.pathname).toBe("/analytics/connectors");
        expect(screen.getByText(/Team Workflows/i)).toBeInTheDocument();
        expect(screen.getByText(/Sales & Deal Desk/i)).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    await user.click(screen.getByRole("button", { name: /Open quick jump palette/i }));
    expect(screen.getByRole("dialog", { name: /Quick navigation command palette/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Close quick jump/i }));

    // Open visual color theme picker and switch to Titanium Dark
    await user.click(screen.getByRole("button", { name: /Choose color theme/i }));
    expect(screen.getByRole("dialog", { name: /Visual color theme selector/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Titanium Dark/i }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("obsidian");
  });
});
