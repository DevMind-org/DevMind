export interface paths {
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health
         * @description Report that the API process is responsive.
         */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Register
         * @description Register a user with a securely hashed password.
         */
        post: operations["register_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Login
         * @description Authenticate a user and return a signed bearer token.
         */
        post: operations["login_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Current User
         * @description Return the authenticated account's public fields.
         */
        get: operations["read_current_user_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Projects
         * @description List projects belonging to the authenticated user.
         */
        get: operations["list_projects_projects_get"];
        put?: never;
        /**
         * Create Project
         * @description Create a project for the authenticated user.
         */
        post: operations["create_project_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/projects/{project_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Project
         * @description Read one project belonging to the authenticated user.
         */
        get: operations["read_project_projects__project_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete Project
         * @description Delete an owned project and its runs (404 for foreign/missing ids).
         */
        delete: operations["delete_project_projects__project_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/llm/v1/models": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Models
         * @description List locally served Ollama models (OpenAI-compatible shape).
         *
         *     Some clients probe `/v1/models` against the API port; answer from
         *     Ollama instead of 404 so those probes succeed silently.
         */
        get: operations["list_models_llm_v1_models_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/llm/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Test Model
         * @description Send a prompt to a configured local model in development only.
         */
        post: operations["test_model_llm_test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/prompt-options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Prompt Options */
        get: operations["prompt_options_runs_prompt_options_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Analysis Runs
         * @description List recent runs owned by the caller, optionally for one project.
         */
        get: operations["list_analysis_runs_runs_get"];
        put?: never;
        /**
         * Create Analysis Run
         * @description Create an analysis run and schedule its graph outside the request handler.
         */
        post: operations["create_analysis_run_runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Analysis Run
         * @description Return status and structured result for an owned analysis run.
         */
        get: operations["read_analysis_run_runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/trace": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Analysis Trace
         * @description Return persisted per-step lifecycle rows for an owned run.
         */
        get: operations["read_analysis_trace_runs__run_id__trace_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/report": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Analysis Report
         * @description Return the final report for an owned run.
         */
        get: operations["read_analysis_report_runs__run_id__report_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/report.md": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Analysis Report Markdown
         * @description Return the final report as Markdown for humans.
         */
        get: operations["read_analysis_report_markdown_runs__run_id__report_md_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Analysis Run
         * @description Cancel a run that has not finished yet.
         */
        post: operations["cancel_analysis_run_runs__run_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/approvals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Approvals
         * @description List pending approvals belonging to the authenticated user's runs.
         */
        get: operations["list_approvals_approvals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/approvals/{approval_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Approve
         * @description Approve one pending sensitive action and resume its paused run.
         */
        post: operations["approve_approvals__approval_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/approvals/{approval_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reject
         * @description Reject one pending sensitive action and cancel its paused run.
         */
        post: operations["reject_approvals__approval_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/audit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Audit Events
         * @description List recent audit events for the authenticated user's runs.
         */
        get: operations["list_audit_events_audit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/github/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Github Status
         * @description Report local token configuration without contacting GitHub or exposing credentials.
         */
        get: operations["github_status_github_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/github/repos": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Github Repos
         * @description List repositories visible to the backend GitHub token via MCP.
         *
         *     Uses the secured runtime (`github.search_repositories`, allow-listed for
         *     `code_analysis`) so policy and audit apply as for agent tool calls.
         *     Without credentials the list is empty. When configured, an MCP
         *     failure surfaces as 502 without exposing the upstream error.
         */
        get: operations["list_github_repos_github_repos_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/models": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Models
         * @description List locally served Ollama models (OpenAI-compatible shape).
         *
         *     Some clients probe `/v1/models` against the API port; answer from
         *     Ollama instead of 404 so those probes succeed silently.
         */
        get: operations["list_models_v1_models_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AdapterTask */
        AdapterTask: {
            /**
             * Key
             * @enum {string}
             */
            key: "stage1" | "stage2" | "stage3" | "stage4" | "t1" | "t2" | "t2_v4" | "t3" | "t4" | "devops_v1";
            /**
             * File
             * @default
             */
            file: string;
            /**
             * Context
             * @default
             */
            context: string;
            /**
             * Tests
             * @default
             */
            tests: string;
            /**
             * Traceback
             * @default
             */
            traceback: string;
            /**
             * Framework
             * @default pytest
             * @enum {string}
             */
            framework: "pytest" | "junit4" | "junit5";
            /**
             * Devops Task
             * @default workflow
             * @enum {string}
             */
            devops_task: "workflow" | "diagnose" | "dockerfile";
        };
        /**
         * AgentStepResponse
         * @description Public persisted lifecycle of one pipeline step.
         */
        AgentStepResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            /** Agent */
            agent: string;
            /** Source Run Ids */
            source_run_ids?: {
                [key: string]: string;
            };
            /** Status */
            status: string;
            /** Model */
            model: string | null;
            /** Prompt Version */
            prompt_version: string | null;
            /** Prompt Tokens */
            prompt_tokens: number | null;
            /** Completion Tokens */
            completion_tokens: number | null;
            /** Latency Ms */
            latency_ms: number | null;
            /** Started At */
            started_at: string | null;
            /** Finished At */
            finished_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /**
         * AnalysisRunCreate
         * @description Request to start an analysis for an owned project.
         */
        AnalysisRunCreate: {
            /**
             * Engine
             * @default ollama
             * @enum {string}
             */
            engine: "ollama" | "adapter";
            adapter_task?: components["schemas"]["AdapterTask"] | null;
            /**
             * Preview
             * @default false
             */
            preview: boolean;
            /**
             * Test Route
             * @default t2
             * @enum {string}
             */
            test_route: "t2" | "t2_ft";
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Target Agent */
            target_agent?: ("code_analysis" | "review" | "test_generation" | "debug" | "quality" | "devops" | "documentation") | null;
            /** Context Run Id */
            context_run_id?: string | null;
            /**
             * Input Handoffs
             * @description Choose outputs by producer. An empty object ignores all previous runs.
             */
            input_handoffs?: {
                [key: string]: string | "latest" | null;
            } | null;
            /**
             * Prompt Option
             * @default default
             */
            prompt_option: string;
        };
        /**
         * AnalysisRunResponse
         * @description Public status and structured result for an analysis run.
         */
        AnalysisRunResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Target Agent */
            target_agent: ("code_analysis" | "review" | "test_generation" | "debug" | "quality" | "devops" | "documentation") | null;
            /** Adapter Key */
            adapter_key?: string | null;
            /** Prompt Option */
            prompt_option: string;
            /** Source Run Ids */
            source_run_ids: {
                [key: string]: string;
            };
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "running" | "completed" | "failed" | "approval_required" | "cancelled";
            /** Report */
            report: {
                [key: string]: unknown;
            } | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Finished At */
            finished_at: string | null;
        };
        /**
         * ApprovalResponse
         * @description Public view of one pending or decided approval.
         */
        ApprovalResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Run Id */
            run_id: string | null;
            /** Action */
            action: string;
            /** Agent */
            agent: string;
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /** Status */
            status: string;
            /** Decided By */
            decided_by: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Decided At */
            decided_at: string | null;
        };
        /**
         * AuditLogResponse
         * @description Public view of one persisted audit event.
         */
        AuditLogResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Run Id */
            run_id: string | null;
            /** Agent */
            agent: string;
            /** Action */
            action: string;
            /** Args Redacted */
            args_redacted: {
                [key: string]: unknown;
            };
            /** Decision */
            decision: string;
            /** Status */
            status: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /**
         * FinalReport
         * @description Complete result of one orchestrated analysis run.
         */
        FinalReport: {
            /** Run Id */
            run_id: string;
            /** Project Id */
            project_id: string;
            /**
             * Status
             * @default completed
             * @enum {string}
             */
            status: "completed" | "partial" | "failed";
            /**
             * Summary
             * @default
             */
            summary: string;
            /** Analysis */
            analysis?: {
                [key: string]: unknown;
            };
            /** Findings */
            findings?: {
                [key: string]: unknown;
            }[];
            /** Review */
            review?: {
                [key: string]: unknown;
            };
            /** Tests */
            tests?: {
                [key: string]: unknown;
            };
            /** Fixes */
            fixes?: {
                [key: string]: unknown;
            };
            /** Quality Gate */
            quality_gate?: {
                [key: string]: unknown;
            };
            /** Devops */
            devops?: {
                [key: string]: unknown;
            };
            /** Documentation */
            documentation?: {
                [key: string]: unknown;
            };
            /** Audit Summary */
            audit_summary?: {
                [key: string]: unknown;
            };
            /** Step Usage */
            step_usage?: components["schemas"]["StepUsage"][];
            /** Errors */
            errors?: {
                [key: string]: unknown;
            }[];
            /**
             * Generated At
             * Format: date-time
             */
            generated_at: string;
        } & {
            [key: string]: unknown;
        };
        /**
         * GitHubRepoResponse
         * @description One repository accessible to the configured GitHub token.
         */
        GitHubRepoResponse: {
            /** Full Name */
            full_name: string;
            /** Name */
            name: string;
            /** Html Url */
            html_url?: string | null;
            /** Description */
            description?: string | null;
            /** Language */
            language?: string | null;
            /**
             * Private
             * @default false
             */
            private: boolean;
            /** Default Branch */
            default_branch?: string | null;
            /** Updated At */
            updated_at?: string | null;
        };
        /** GitHubStatus */
        GitHubStatus: {
            /** Configured */
            configured: boolean;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /**
         * LLMTestRequest
         * @description Prompt and generation options for a local model test.
         */
        LLMTestRequest: {
            /** Prompt */
            prompt: string;
            /** System */
            system?: string | null;
            /**
             * Model
             * @default qwen2.5-coder:7b
             * @enum {string}
             */
            model: "qwen2.5-coder:7b" | "phi4-mini:latest";
            /**
             * Temperature
             * @default 0
             */
            temperature: number;
            /**
             * Num Predict
             * @default 250
             */
            num_predict: number;
        };
        /**
         * LLMTestResponse
         * @description Response from a model test request.
         */
        LLMTestResponse: {
            /** Text */
            text: string;
            /** Model */
            model: string;
            /** Prompt Tokens */
            prompt_tokens: number;
            /** Completion Tokens */
            completion_tokens: number;
            /** Latency Ms */
            latency_ms: number;
        };
        /**
         * LocalFile
         * @description Only relative paths under the chosen directory can enter the sandbox.
         */
        LocalFile: {
            /** Path */
            path: string;
            /** Content */
            content: string;
        };
        /**
         * ProjectCreate
         * @description Project creation payload.
         */
        ProjectCreate: {
            /** Name */
            name: string;
            /** Repo Url */
            repo_url?: string | null;
            /** Local Files */
            local_files?: components["schemas"]["LocalFile"][] | null;
        };
        /**
         * ProjectResponse
         * @description Public project data.
         */
        ProjectResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            /** Repo Url */
            repo_url: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Local Paths */
            local_paths?: string[] | null;
        };
        /**
         * StepUsage
         * @description Token and latency accounting for one pipeline step.
         */
        StepUsage: {
            /** Step */
            step: string;
            /** Agent */
            agent: string;
            /** Model */
            model?: string | null;
            /** Prompt Version */
            prompt_version?: string | null;
            /** Prompt Tokens */
            prompt_tokens?: number | null;
            /** Completion Tokens */
            completion_tokens?: number | null;
            /** Latency Ms */
            latency_ms?: number | null;
        } & {
            [key: string]: unknown;
        };
        /**
         * TokenResponse
         * @description Bearer access token response.
         */
        TokenResponse: {
            /** Access Token */
            access_token: string;
            /**
             * Token Type
             * @default bearer
             */
            token_type: string;
        };
        /**
         * UserLogin
         * @description Login payload.
         */
        UserLogin: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * UserRegister
         * @description Registration payload.
         */
        UserRegister: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * UserResponse
         * @description Public user data.
         */
        UserResponse: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /**
         * _ModelListItem
         * @description One Ollama model entry in OpenAI-compatible list format.
         */
        _ModelListItem: {
            /** Id */
            id: string;
            /**
             * Object
             * @default model
             */
            object: string;
            /**
             * Created
             * @default 0
             */
            created: number;
            /**
             * Owned By
             * @default library
             */
            owned_by: string;
        };
        /**
         * _ModelListResponse
         * @description OpenAI-compatible `GET /v1/models` payload.
         */
        _ModelListResponse: {
            /**
             * Object
             * @default list
             */
            object: string;
            /** Data */
            data?: components["schemas"]["_ModelListItem"][];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
    register_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserRegister"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    login_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserLogin"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_current_user_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
        };
    };
    list_projects_projects_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectResponse"][];
                };
            };
        };
    };
    create_project_projects_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_project_projects__project_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_project_projects__project_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_models_llm_v1_models_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["_ModelListResponse"];
                };
            };
        };
    };
    test_model_llm_test_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LLMTestRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LLMTestResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    prompt_options_runs_prompt_options_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    list_analysis_runs_runs_get: {
        parameters: {
            query?: {
                project_id?: string | null;
                output_agent?: ("code_analysis" | "review" | "test_generation" | "debug" | "quality" | "devops" | "documentation") | null;
                run_id?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnalysisRunResponse"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_analysis_run_runs_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnalysisRunCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnalysisRunResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_analysis_run_runs__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnalysisRunResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_analysis_trace_runs__run_id__trace_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentStepResponse"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_analysis_report_runs__run_id__report_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FinalReport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_analysis_report_markdown_runs__run_id__report_md_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_analysis_run_runs__run_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnalysisRunResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_approvals_approvals_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalResponse"][];
                };
            };
        };
    };
    approve_approvals__approval_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                approval_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_approvals__approval_id__reject_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                approval_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_audit_events_audit_get: {
        parameters: {
            query?: {
                run_id?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuditLogResponse"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_status_github_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitHubStatus"];
                };
            };
        };
    };
    list_github_repos_github_repos_get: {
        parameters: {
            query?: {
                query?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitHubRepoResponse"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_models_v1_models_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["_ModelListResponse"];
                };
            };
        };
    };
}
