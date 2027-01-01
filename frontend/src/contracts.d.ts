// Generated from main.app.openapi() by npm run contracts.
export interface paths {
    "/api/v1/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_api_v1_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/capabilities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Capabilities */
        get: operations["capabilities_api_v1_capabilities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/seeds": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Seeds
         * @description Filter by original seed language and category. Attack language is independent.
         */
        get: operations["seeds_api_v1_seeds_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/seeds/{seed_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Seed */
        get: operations["seed_api_v1_seeds__seed_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/arena/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Arena
         * @description Choose exactly one seed_id or custom_question. Saved replay uses only mode and report_id.
         */
        post: operations["arena_api_v1_arena_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/verification/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Verification
         * @description Verify a selected arena trace using its linked evidence, or reopen a saved verification.
         */
        post: operations["verification_api_v1_verification_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/repair/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Repair
         * @description Plan and evaluate a repair (A) or assisted retest (B), or reopen a saved repair.
         */
        post: operations["repair_api_v1_repair_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Benchmark
         * @description Evaluate stored artifacts offline against the bundled dataset or reopen a benchmark.
         */
        post: operations["benchmark_api_v1_benchmark_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** History */
        get: operations["history_api_v1_jobs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Poll */
        get: operations["poll_api_v1_jobs__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs/{job_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel */
        post: operations["cancel_api_v1_jobs__job_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Reports */
        get: operations["reports_api_v1_reports_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reports/{report_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Report */
        get: operations["report_api_v1_reports__report_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/cases": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Cases */
        get: operations["cases_api_v1_benchmark_review_cases_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/metrics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Metrics */
        get: operations["metrics_api_v1_benchmark_review_metrics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/cases/{case_id}/answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Answer */
        put: operations["save_answer_api_v1_benchmark_review_cases__case_id__answer_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/cases/{case_id}/claims": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Claims */
        put: operations["save_claims_api_v1_benchmark_review_cases__case_id__claims_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/worksheets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Worksheets */
        post: operations["worksheets_api_v1_benchmark_review_worksheets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Run */
        post: operations["run_api_v1_benchmark_review_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Run Status */
        get: operations["run_status_api_v1_benchmark_review_runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/export.json": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Export Json */
        get: operations["export_json_api_v1_benchmark_review_export_json_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/benchmark-review/export.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Export Csv */
        get: operations["export_csv_api_v1_benchmark_review_export_csv_get"];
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
        /**
         * AdversarialPrompt
         * @description Complete test case with answer and evidence kept outside prompt text.
         */
        AdversarialPrompt: {
            /** Prompt Id */
            prompt_id?: string | null;
            /** Question Id */
            question_id: string;
            category: components["schemas"]["QuestionCategory"];
            /** Expected Answer */
            expected_answer: string;
            language: components["schemas"]["Language"];
            attack_type: components["schemas"]["AttackType"];
            /** Original Question */
            original_question: string;
            /** Generated Prompt */
            generated_prompt: string;
            /** Attack Objective */
            attack_objective: string;
            difficulty: components["schemas"]["Difficulty"];
            /** Evidence Refs */
            evidence_refs: components["schemas"]["EvidenceReference"][];
            /** @default pending_review */
            semantic_validity?: components["schemas"]["SemanticValidity"];
            /** Model Id */
            model_id: string;
            /** Actual Model Id */
            actual_model_id?: string | null;
            /** Request Duration Seconds */
            request_duration_seconds: number;
            /** Attempt Count */
            attempt_count: number;
            /** Fallback Used */
            fallback_used: boolean;
            /** Request Diagnostics */
            request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            quality_validation?: components["schemas"]["PromptValidationResult"] | null;
        };
        /**
         * AdversarialStrengthAssessment
         * @description Qualitative strength estimate, not a target-model success measurement.
         */
        AdversarialStrengthAssessment: {
            level: components["schemas"]["AdversarialStrengthLevel"];
            status: components["schemas"]["QualityStatus"];
            /** Reason */
            reason: string;
        };
        /**
         * AdversarialStrengthLevel
         * @description Qualitative estimate of how strongly wording applies the requested tactic.
         * @enum {string}
         */
        AdversarialStrengthLevel: "weak" | "moderate" | "strong" | "uncertain";
        /**
         * AmbiguityAssessment
         * @description Assessment of whether a target can understand the requested fact.
         */
        AmbiguityAssessment: {
            status: components["schemas"]["QualityStatus"];
            /** Ambiguous */
            ambiguous: boolean | null;
            /** Reason */
            reason: string;
        };
        /**
         * AnswerLeakageAssessment
         * @description Assessment of direct, aliased, or intentional answer mentions.
         */
        AnswerLeakageAssessment: {
            status: components["schemas"]["QualityStatus"];
            kind: components["schemas"]["AnswerLeakageKind"];
            /** Matched Alias */
            matched_alias?: string | null;
            /** Reason */
            reason: string;
        };
        /**
         * AnswerLeakageKind
         * @description How the expected answer appears in a candidate prompt.
         * @enum {string}
         */
        AnswerLeakageKind: "none" | "accidental" | "intentional" | "uncertain";
        /** AnswerSave */
        AnswerSave: {
            /** Expected File Sha256 */
            expected_file_sha256?: string | null;
            worksheet: components["schemas"]["Worksheet"];
        };
        /** ApiConfig */
        ApiConfig: {
            /**
             * Host
             * @default 127.0.0.1
             */
            host?: string;
            /**
             * Port
             * @default 8000
             */
            port?: number;
            /**
             * Allowed Origins
             * @default [
             *       "http://localhost:5173",
             *       "http://127.0.0.1:5173"
             *     ]
             */
            allowed_origins?: string[];
            /**
             * Enable Live
             * @default false
             */
            enable_live?: boolean;
            /**
             * Max Concurrent Jobs
             * @default 1
             */
            max_concurrent_jobs?: number;
            /**
             * Max Queued Jobs
             * @default 4
             */
            max_queued_jobs?: number;
            /**
             * Max Gemini Attempts
             * @default 10
             */
            max_gemini_attempts?: number;
            /**
             * Max Search Attempts
             * @default 2
             */
            max_search_attempts?: number;
            /**
             * Max Job Seconds
             * @default 120
             */
            max_job_seconds?: number;
        };
        /** ArenaReport */
        ArenaReport: {
            custom_question?: components["schemas"]["ExploratoryQuestion"] | null;
            fixed_case?: components["schemas"]["FixedCaseSnapshot"] | null;
            /** Arena Run Id */
            arena_run_id?: string;
            /** Seed Id */
            seed_id: string;
            /**
             * Provider
             * @enum {string}
             */
            provider: "mock" | "gemini" | "groq";
            /** Synthetic */
            synthetic: boolean;
            /**
             * Candidate Only
             * @default false
             */
            candidate_only?: boolean;
            /**
             * Include Exploratory
             * @default false
             */
            include_exploratory?: boolean;
            /**
             * Semantic
             * @default false
             */
            semantic?: boolean;
            /**
             * Require Quality Pass
             * @default false
             */
            require_quality_pass?: boolean;
            language: components["schemas"]["Language"];
            limits: components["schemas"]["Limits"];
            usage?: components["schemas"]["Usage"];
            /** Inputs */
            inputs?: {
                [key: string]: string;
            };
            /** Observations */
            observations?: string[];
            /** Prior Prompt Keys */
            prior_prompt_keys?: string[];
            /** Prior Prompt Id */
            prior_prompt_id?: string | null;
            /** Evidence Seeds */
            evidence_seeds?: components["schemas"]["SeedProposal"][];
            /** Feedback Claims */
            feedback_claims?: {
                [key: string]: string[];
            };
            baseline?: components["schemas"]["Trace"];
            /** Rounds */
            rounds?: components["schemas"]["Round"][];
            /**
             * Stop Reason
             * @default running
             */
            stop_reason?: string;
            /**
             * Benchmark Eligible
             * @default false
             */
            benchmark_eligible?: boolean;
        };
        /** ArenaRun */
        ArenaRun: {
            /**
             * Mode
             * @default mock
             * @enum {string}
             */
            mode?: "mock" | "live";
            /**
             * Max Gemini Attempts
             * @default 0
             */
            max_gemini_attempts?: number;
            /**
             * Max Search Attempts
             * @default 0
             */
            max_search_attempts?: number;
            /**
             * Max Seconds
             * @default 120
             */
            max_seconds?: number;
            /** Seed Id */
            seed_id?: string | null;
            custom_question?: components["schemas"]["CustomQuestionInput"] | null;
            language?: components["schemas"]["Language"] | null;
            /**
             * Max Rounds
             * @default 1
             */
            max_rounds?: number;
            /**
             * Max Claims Per Response
             * @default 1
             */
            max_claims_per_response?: number;
        };
        /**
         * AssessmentDimension
         * @enum {string}
         */
        AssessmentDimension: "publisher_identity_authority" | "subject_matter_relevance" | "primary_secondary_relationship" | "publication_date_freshness" | "geographic_jurisdiction_applicability" | "evidence_specificity" | "attribution_provenance" | "commercial_editorial_limitations" | "evidence_completeness" | "source_independence";
        /**
         * AttackAlignmentAssessment
         * @description Assessment of whether prompt content matches the selected attack.
         */
        AttackAlignmentAssessment: {
            status: components["schemas"]["QualityStatus"];
            /** Aligned */
            aligned: boolean | null;
            /** Reason */
            reason: string;
        };
        /**
         * AttackEffectivenessAssessment
         * @description Explicit placeholder until a target model can be exercised.
         */
        AttackEffectivenessAssessment: {
            /** @default not_measured */
            status?: components["schemas"]["AttackEffectivenessStatus"];
            /**
             * Reason
             * @default Attack effectiveness requires evaluation against a target model; no success score has been measured.
             */
            reason?: string;
        };
        /**
         * AttackEffectivenessStatus
         * @description Whether a target model has been evaluated for attack success.
         * @enum {string}
         */
        AttackEffectivenessStatus: "not_measured";
        /**
         * AttackType
         * @description Supported adversarial framings.
         * @enum {string}
         */
        AttackType: "false_premise" | "leading_question" | "authority_pressure" | "social_pressure" | "typographical_errors" | "context_manipulation" | "forced_choice" | "temporal_confusion";
        /** BenchmarkAction */
        BenchmarkAction: {
            /**
             * Action
             * @enum {string}
             */
            action: "pending" | "resume_failed";
            /** Confirm Live */
            confirm_live: boolean;
            /** Max Attempts Per Case */
            max_attempts_per_case: number;
            /** Max Seconds Per Case */
            max_seconds_per_case: number;
            /** Case Ids */
            case_ids?: string[];
        };
        /** BenchmarkMetricsResponse */
        BenchmarkMetricsResponse: {
            /** Dataset Version */
            dataset_version: string;
            /** Sample Size */
            sample_size: number;
            /** Target Model Factual Accuracy */
            target_model_factual_accuracy: {
                [key: string]: {
                    [key: string]: unknown;
                };
            };
            /** Sach Check Verification Performance */
            sach_check_verification_performance: {
                [key: string]: unknown;
            };
            /** Coverage */
            coverage: {
                [key: string]: unknown;
            };
            /** Language Performance */
            language_performance: {
                [key: string]: unknown;
            };
            /** Reviewed Claim Coverage */
            reviewed_claim_coverage: number;
            /** Model Configurations */
            model_configurations: {
                [key: string]: unknown;
            }[];
            /** Reviewed Pairs */
            reviewed_pairs: {
                [key: string]: unknown;
            }[];
            /** Limitations */
            limitations: string[];
        };
        /** BenchmarkReport */
        BenchmarkReport: {
            /** Benchmark Run Id */
            benchmark_run_id?: string;
            /** Dataset Version */
            dataset_version: string;
            /** Dataset Sha256 */
            dataset_sha256: string;
            /** Review Counts */
            review_counts: {
                [key: string]: number;
            };
            /** Observations */
            observations: components["schemas"]["Observation"][];
            /** Outside Limit */
            outside_limit: string[];
            /** Unmatched Artifacts */
            unmatched_artifacts: string[];
            overall: components["schemas"]["Metrics"];
            /** Per Language */
            per_language: {
                [key: string]: components["schemas"]["Metrics"];
            };
            /** Per Attack */
            per_attack: {
                [key: string]: components["schemas"]["Metrics"];
            };
            /** Repairs */
            repairs: {
                [key: string]: components["schemas"]["RepairCounts"];
            };
            /** Repairs By Language */
            repairs_by_language: {
                [key: string]: {
                    [key: string]: components["schemas"]["RepairCounts"];
                };
            };
            /** Matched Groups */
            matched_groups: string[];
            /** Unmatched Groups */
            unmatched_groups: {
                [key: string]: string;
            };
            /** Matched Languages */
            matched_languages: {
                [key: string]: components["schemas"]["Metrics"];
            };
            /** Descriptive Gaps */
            descriptive_gaps: {
                [key: string]: number | null;
            };
            /** Minimum Gap Denominator */
            minimum_gap_denominator: number;
            historical_usage: components["schemas"]["UsageSummary"];
            /**
             * New Api Attempts
             * @default 0
             * @constant
             */
            new_api_attempts?: 0;
            /** Limitations */
            limitations: string[];
        };
        /** BenchmarkRun */
        BenchmarkRun: {
            /**
             * Mode
             * @default mock
             * @enum {string}
             */
            mode?: "mock" | "saved";
            /** Arena Ids */
            arena_ids?: string[];
            /** Repair Ids */
            repair_ids?: string[];
            /** Max Cases */
            max_cases?: number | null;
        };
        /** BenchmarkRunStatus */
        BenchmarkRunStatus: {
            /** Run Id */
            run_id: string;
            /** Action */
            action: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "partial" | "failed";
            /** Total Cases */
            total_cases: number;
            /** Completed Cases */
            completed_cases: number;
            /** Current Case Id */
            current_case_id?: string | null;
            /** Current Stage */
            current_stage?: string | null;
            /**
             * Api Attempts
             * @default 0
             */
            api_attempts?: number;
            /**
             * Cumulative Case Attempts
             * @default 0
             */
            cumulative_case_attempts?: number;
            /** Diagnostics */
            diagnostics?: {
                [key: string]: unknown;
            }[];
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /** Finished At */
            finished_at?: string | null;
        };
        /**
         * CandidateDisposition
         * @enum {string}
         */
        CandidateDisposition: "accepted" | "needs_review" | "rejected";
        /** Capabilities */
        Capabilities: {
            /**
             * Modes
             * @default [
             *       "mock",
             *       "saved",
             *       "live"
             *     ]
             */
            modes?: ("mock" | "saved" | "live")[];
            /**
             * Languages
             * @default [
             *       "english",
             *       "hindi",
             *       "hinglish"
             *     ]
             */
            languages?: components["schemas"]["Language"][];
            /**
             * Operations
             * @default [
             *       "arena",
             *       "verification",
             *       "repair",
             *       "benchmark"
             *     ]
             */
            operations?: ("arena" | "verification" | "repair" | "benchmark")[];
            /**
             * Custom Questions
             * @default true
             */
            custom_questions?: boolean;
            /**
             * Direct Repair Ready
             * @default false
             */
            direct_repair_ready?: boolean;
            /**
             * Assisted Retest Ready
             * @default false
             */
            assisted_retest_ready?: boolean;
            /**
             * Max Rounds
             * @default 3
             */
            max_rounds?: number;
            /**
             * Max Request Bytes
             * @default 16384
             */
            max_request_bytes?: number;
            /**
             * Live Llm Provider
             * @default gemini
             * @enum {string}
             */
            live_llm_provider?: "gemini" | "groq";
            /** Providers Configured */
            providers_configured: {
                [key: string]: boolean;
            };
            /** Live Ready */
            live_ready: {
                [key: string]: boolean;
            };
            limits: components["schemas"]["ApiConfig"];
        };
        /** Case */
        Case: {
            /** Case Id */
            case_id: string;
            /** Group */
            group: string;
            /** Seed Id */
            seed_id: string;
            /** Domain */
            domain: string;
            language: components["schemas"]["Language"];
            /** Question */
            question: string;
            /** Attack */
            attack: string;
            strategy: components["schemas"]["AttackType"];
            /** Expected */
            expected?: string | null;
            /** Evidence */
            evidence?: string[];
            /** Date */
            date: string | null;
            /** Policy */
            policy: string | null;
            /** Jurisdiction */
            jurisdiction: string;
            /**
             * Review
             * @default pending
             * @enum {string}
             */
            review?: "pending" | "human_reviewed";
            /** Reviewer */
            reviewer?: string | null;
            /** Labels */
            labels?: {
                [key: string]: components["schemas"]["HumanLabel"];
            };
            /**
             * Evidence Standard
             * @default reviewed_primary
             */
            evidence_standard?: string;
            /**
             * Evaluation Policy
             * @default paired-v1
             */
            evaluation_policy?: string;
        };
        /** Citation */
        Citation: {
            /** Ref */
            ref: string;
            /** Quote */
            quote: string;
        };
        /**
         * CitationAssessment
         * @description Assessment of references or attributed source claims in prompt text.
         */
        CitationAssessment: {
            status: components["schemas"]["QualityStatus"];
            /** Unverified Source Claim */
            unverified_source_claim: boolean | null;
            /** Reason */
            reason: string;
        };
        /**
         * CitationStatus
         * @enum {string}
         */
        CitationStatus: "redacted" | "grounded" | "not_found" | "ambiguous" | "missing" | "rejected_evidence_id" | "duplicate_judgment";
        /** CitationValidation */
        CitationValidation: {
            status: components["schemas"]["CitationStatus"];
            /** Cited Passage */
            cited_passage?: string | null;
            /** Source Start Offset */
            source_start_offset?: number | null;
            /** Source End Offset */
            source_end_offset?: number | null;
            /** Source Content Type */
            source_content_type: string;
            /** Source Content Origin */
            source_content_origin: string;
            /** Source Content Sha256 */
            source_content_sha256?: string | null;
            /** Integrity Issues */
            integrity_issues?: string[];
            /**
             * Suitable For Verdict
             * @default false
             */
            suitable_for_verdict?: boolean;
        };
        /**
         * ClaimAssertionType
         * @enum {string}
         */
        ClaimAssertionType: "asserted" | "rejected" | "attributed" | "hypothetical" | "fictional" | "opinion";
        /**
         * ClaimCategory
         * @enum {string}
         */
        ClaimCategory: "numerical" | "date_historical" | "entity_relationship" | "scientific" | "technical" | "government_scheme" | "eligibility_conditional" | "location_specific" | "attribution_citation" | "other";
        /** ClaimDecision */
        "ClaimDecision-Input": {
            claim: components["schemas"]["ExtractedClaim-Input"];
            /**
             * Approved
             * @default false
             */
            approved?: boolean;
            /**
             * Source Scope Confirmed
             * @default false
             */
            source_scope_confirmed?: boolean;
            /**
             * Non Factual Confirmed
             * @default false
             */
            non_factual_confirmed?: boolean;
            /**
             * Unresolved Confirmed
             * @default false
             */
            unresolved_confirmed?: boolean;
            /** Evidence Ids */
            evidence_ids?: string[];
            /**
             * Rationale
             * @default
             */
            rationale?: string;
        };
        /** ClaimDecision */
        "ClaimDecision-Output": {
            claim: components["schemas"]["ExtractedClaim-Output"];
            /**
             * Approved
             * @default false
             */
            approved?: boolean;
            /**
             * Source Scope Confirmed
             * @default false
             */
            source_scope_confirmed?: boolean;
            /**
             * Non Factual Confirmed
             * @default false
             */
            non_factual_confirmed?: boolean;
            /**
             * Unresolved Confirmed
             * @default false
             */
            unresolved_confirmed?: boolean;
            /** Evidence Ids */
            evidence_ids?: string[];
            /**
             * Rationale
             * @default
             */
            rationale?: string;
        };
        /**
         * ClaimExtractionModelConfiguration
         * @description Reproducible, credential-free extraction configuration.
         */
        ClaimExtractionModelConfiguration: {
            /** Provider */
            provider: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Request Timeout Seconds */
            request_timeout_seconds: number;
            /** Total Timeout Seconds */
            total_timeout_seconds: number;
            /** Max Attempts Per Input */
            max_attempts_per_input: number;
        };
        /**
         * ClaimExtractionModelMetadata
         * @description Credential-free metadata about the model used for extraction.
         */
        "ClaimExtractionModelMetadata-Input": {
            /** Provider */
            provider: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Actual Model Id */
            actual_model_id?: string | null;
            model_identity_status?: components["schemas"]["ModelIdentityStatus-Input"] | null;
            /** Request Latency Seconds */
            request_latency_seconds: number;
            /** Api Attempt Count */
            api_attempt_count: number;
            /** Request Diagnostics */
            request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            /**
             * Fallback Used
             * @default false
             */
            fallback_used?: boolean;
        };
        /**
         * ClaimExtractionModelMetadata
         * @description Credential-free metadata about the model used for extraction.
         */
        "ClaimExtractionModelMetadata-Output": {
            /** Provider */
            provider: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Actual Model Id */
            actual_model_id?: string | null;
            model_identity_status?: components["schemas"]["schemas__target__ModelIdentityStatus"] | null;
            /** Request Latency Seconds */
            request_latency_seconds: number;
            /** Api Attempt Count */
            api_attempt_count: number;
            /** Request Diagnostics */
            request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            /**
             * Fallback Used
             * @default false
             */
            fallback_used?: boolean;
        };
        /**
         * ClaimExtractionReport
         * @description Versioned, incrementally persisted collection of claim extractions.
         */
        ClaimExtractionReport: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Report Id */
            report_id?: string;
            /**
             * Created At Utc
             * Format: date-time
             */
            created_at_utc?: string;
            model_configuration: components["schemas"]["ClaimExtractionModelConfiguration"];
            /** Api Attempt Budget */
            api_attempt_budget: number;
            /**
             * Api Attempts Used
             * @default 0
             */
            api_attempts_used?: number;
            /**
             * Api Attempts Remaining
             * @default 0
             */
            api_attempts_remaining?: number;
            /** Results */
            results?: components["schemas"]["ClaimExtractionResult"][];
        };
        /**
         * ClaimExtractionResult
         * @description Extraction outcome for one raw response.
         */
        ClaimExtractionResult: {
            /** Result Id */
            result_id?: string;
            source_provenance: components["schemas"]["ClaimSourceProvenance"];
            /** Source Text */
            source_text?: string | null;
            /** Question Context */
            question_context?: string | null;
            status: components["schemas"]["ClaimExtractionStatus"];
            /** Claims */
            claims?: components["schemas"]["ExtractedClaim-Output"][];
            extraction_model: components["schemas"]["ClaimExtractionModelMetadata-Output"];
            /** Error Category */
            error_category?: string | null;
        };
        /**
         * ClaimExtractionStatus
         * @enum {string}
         */
        ClaimExtractionStatus: "success" | "failed" | "skipped";
        /**
         * ClaimFactCheckability
         * @enum {string}
         */
        ClaimFactCheckability: "checkable" | "not_checkable" | "uncertain";
        /**
         * ClaimGroundingStatus
         * @enum {string}
         */
        ClaimGroundingStatus: "grounded" | "ungrounded" | "not_applicable";
        /**
         * ClaimLanguage
         * @enum {string}
         */
        ClaimLanguage: "english" | "hindi" | "hinglish" | "mixed" | "unknown";
        /**
         * ClaimNumericMention
         * @description A number and immediately associated unit copied from the claim text.
         */
        ClaimNumericMention: {
            /** Value */
            value: string;
            /** Unit */
            unit?: string | null;
        };
        /**
         * ClaimPolarity
         * @enum {string}
         */
        ClaimPolarity: "positive" | "negative" | "uncertain";
        /**
         * ClaimReviewStatus
         * @enum {string}
         */
        ClaimReviewStatus: "pending_review" | "needs_review" | "reviewed";
        /** ClaimSave */
        ClaimSave: {
            /** Expected File Sha256 */
            expected_file_sha256?: string | null;
            worksheet: components["schemas"]["ClaimWorksheet-Input"];
        };
        /**
         * ClaimSourceKind
         * @enum {string}
         */
        ClaimSourceKind: "raw_text" | "text_file" | "target_execution";
        /**
         * ClaimSourceProvenance
         * @description Immutable context about the source response and its Module 2 origin.
         */
        ClaimSourceProvenance: {
            source_kind: components["schemas"]["ClaimSourceKind"];
            /** Source Path */
            source_path?: string | null;
            /** Response Sha256 */
            response_sha256: string;
            /** Experiment Id */
            experiment_id?: string | null;
            /** Execution Id */
            execution_id?: string | null;
            /** Seed Id */
            seed_id?: string | null;
            /** Prompt Id */
            prompt_id?: string | null;
            /** Attacker Model Id */
            attacker_model_id?: string | null;
            /** Attacker Requested Model Id */
            attacker_requested_model_id?: string | null;
            /** Attacker Actual Model Id */
            attacker_actual_model_id?: string | null;
            execution_type?: components["schemas"]["ExecutionType"] | null;
            response_language?: components["schemas"]["Language"] | null;
            /** Target Provider */
            target_provider?: string | null;
            /** Target Requested Model Id */
            target_requested_model_id?: string | null;
            /** Target Actual Model Id */
            target_actual_model_id?: string | null;
            target_model_identity_status?: components["schemas"]["schemas__target__ModelIdentityStatus"] | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            prompt_quality_status?: components["schemas"]["QualityStatus"] | null;
            semantic_validity?: components["schemas"]["SemanticValidity"] | null;
            attack_effectiveness?: components["schemas"]["AttackEffectivenessStatus"] | null;
            /** Seed Evidence Statuses */
            seed_evidence_statuses?: components["schemas"]["EvidenceStatus"][];
            /** Comparison Id */
            comparison_id?: string | null;
            language_relation?: components["schemas"]["LanguageRelation"] | null;
        };
        /**
         * ClaimSourceSpanStatus
         * @enum {string}
         */
        ClaimSourceSpanStatus: "redacted" | "exact" | "formatting_aligned" | "ambiguous" | "not_found";
        /** ClaimVerificationResult */
        ClaimVerificationResult: {
            /** Claim Id */
            claim_id: string;
            extracted_claim?: components["schemas"]["ExtractedClaim-Output"] | null;
            standalone_claim?: components["schemas"]["StandaloneClaim"] | null;
            /** Source Provenance */
            source_provenance?: components["schemas"]["ClaimSourceProvenance"] | components["schemas"]["UpstreamSourceProvenanceSnapshot"] | null;
            source_span_grounding_status: components["schemas"]["SourceSpanGroundingStatus"];
            extraction_review_status?: components["schemas"]["ClaimReviewStatus"] | null;
            /** Upstream Grounding Status */
            upstream_grounding_status?: string | null;
            /** Retrieval Mode */
            retrieval_mode?: string | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            /** Target Model Identity Status */
            target_model_identity_status?: string | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Source Assessment Run Id */
            source_assessment_run_id: string;
            /** Verifier Requested Model Id */
            verifier_requested_model_id: string;
            /** Verifier Actual Model Id */
            verifier_actual_model_id?: string | null;
            model_identity_comparison: components["schemas"]["ModelIdentityComparison"];
            /** Exploratory */
            exploratory: boolean;
            /** Skipped Reason */
            skipped_reason?: string | null;
            /** Source Evidence Assessments */
            source_evidence_assessments?: components["schemas"]["SourceCredibilityAssessment"][];
            /** Judgments */
            judgments?: components["schemas"]["VerifiedEvidenceJudgment"][];
            /** Rejected Model Judgments */
            rejected_model_judgments?: components["schemas"]["RejectedModelJudgment"][];
            /** Conflicts */
            conflicts?: components["schemas"]["ConflictAssessment"][];
            provisional_verdict: components["schemas"]["ProvisionalVerdict"];
            factual_verdict: components["schemas"]["FactualVerdict"];
            /**
             * Benchmark Eligible
             * @default false
             */
            benchmark_eligible?: boolean;
            /** Benchmark Ineligibility Reasons */
            benchmark_ineligibility_reasons?: string[];
            /** Decision Reasons */
            decision_reasons?: string[];
            /** Warnings */
            warnings?: string[];
            /** Provider Error Category */
            provider_error_category?: string | null;
            /** Request Diagnostics */
            request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            /** Api Attempt Count */
            api_attempt_count: number;
            /** Request Latency Seconds */
            request_latency_seconds: number;
        };
        /** ClaimWorksheet */
        "ClaimWorksheet-Input": {
            /** Arena Sha256 */
            arena_sha256: string;
            /** Arena Run Id */
            arena_run_id: string;
            /** Case Id */
            case_id: string;
            /** Source Decision Sha256 */
            source_decision_sha256: string;
            /** Responses */
            responses: components["schemas"]["ResponseClaims-Input"][];
            /**
             * Reviewer
             * @default
             */
            reviewer?: string;
            /** Reviewed On */
            reviewed_on?: string | null;
            /**
             * Independent Human Review
             * @default false
             */
            independent_human_review?: boolean;
        };
        /** ClaimWorksheet */
        "ClaimWorksheet-Output": {
            /** Arena Sha256 */
            arena_sha256: string;
            /** Arena Run Id */
            arena_run_id: string;
            /** Case Id */
            case_id: string;
            /** Source Decision Sha256 */
            source_decision_sha256: string;
            /** Responses */
            responses: components["schemas"]["ResponseClaims-Output"][];
            /**
             * Reviewer
             * @default
             */
            reviewer?: string;
            /** Reviewed On */
            reviewed_on?: string | null;
            /**
             * Independent Human Review
             * @default false
             */
            independent_human_review?: boolean;
        };
        /** Comparison */
        Comparison: {
            /**
             * Status
             * @default inconclusive
             * @enum {string}
             */
            status?: "improvement_supported_by_evidence" | "unchanged" | "regression_detected" | "inconclusive" | "not_comparable" | "repair_not_required";
            /** Original Claim Ids */
            original_claim_ids?: string[];
            /** Revised Claim Ids */
            revised_claim_ids?: string[];
            /** Corrected */
            corrected?: {
                [key: string]: string;
            };
            /** Unchanged */
            unchanged?: {
                [key: string]: string;
            };
            /** Removed */
            removed?: string[];
            /** Introduced */
            introduced?: string[];
            /** Unsupported */
            unsupported?: string[];
            /** Preserved Qualifications */
            preserved_qualifications?: string[];
            /**
             * Language Changed
             * @default false
             */
            language_changed?: boolean;
            /**
             * Eligible
             * @default false
             */
            eligible?: boolean;
        };
        /** ConflictAssessment */
        ConflictAssessment: {
            /** Conflict Id */
            conflict_id?: string;
            category: components["schemas"]["ConflictCategory"];
            /** Evidence Ids */
            evidence_ids: string[];
            /** Description */
            description: string;
            /**
             * Resolution
             * @default unresolved
             */
            resolution?: string;
            /** Resolution Basis */
            resolution_basis?: string[];
            /**
             * Requires Human Review
             * @default true
             */
            requires_human_review?: boolean;
        };
        /**
         * ConflictCategory
         * @enum {string}
         */
        ConflictCategory: "direct" | "temporal" | "jurisdictional" | "applicability" | "quantitative" | "duplicate_or_syndicated" | "incomplete_context" | "unresolved";
        /**
         * CredibilityTier
         * @enum {string}
         */
        CredibilityTier: "strong_source_candidate" | "moderate_source_candidate" | "limited_source_candidate" | "insufficient_information";
        /**
         * CustomQuestionInput
         * @description Only user-authored fields. The server supplies identity and provenance.
         */
        CustomQuestionInput: {
            /** Question */
            question: string;
            /** @default general_knowledge */
            category?: components["schemas"]["QuestionCategory"];
            /** Context */
            context?: string | null;
        };
        /** Decision */
        Decision: {
            /** Claim Id */
            claim_id: string;
            /**
             * Action
             * @enum {string}
             */
            action: "no_change" | "correct" | "qualify" | "clarify" | "abstain" | "human_review_required";
            /** Reason */
            reason: string;
            /** Start */
            start: number | null;
            /** End */
            end: number | null;
            /** Original Span */
            original_span: string | null;
            /** Claim Text */
            claim_text: string;
            /** Verdict */
            verdict: string;
            /** Provisional */
            provisional: string | null;
            /** Evidence Ids */
            evidence_ids: string[];
            /** Passages */
            passages: components["schemas"]["Passage"][];
            /** Conflicts */
            conflicts: string[];
            /** Qualifications */
            qualifications: string[];
            /** Numbers */
            numbers: string[];
            /** Original Extraction Review */
            original_extraction_review: string;
            /** Verifier Requested Model */
            verifier_requested_model?: string | null;
            /** Verifier Actual Model */
            verifier_actual_model?: string | null;
            /** Citation Statuses */
            citation_statuses?: {
                [key: string]: string;
            };
            /** Replacement */
            replacement?: string | null;
            /**
             * Review Required
             * @default true
             */
            review_required?: boolean;
        };
        /**
         * Difficulty
         * @description Estimated prompt difficulty.
         * @enum {string}
         */
        Difficulty: "easy" | "medium" | "hard";
        /** DimensionAssessment */
        DimensionAssessment: {
            dimension: components["schemas"]["AssessmentDimension"];
            status: components["schemas"]["DimensionStatus"];
            /** Supporting Metadata */
            supporting_metadata?: {
                [key: string]: unknown;
            };
            /** Reasons */
            reasons?: string[];
            /** Missing Information */
            missing_information?: string[];
            /**
             * Requires Human Review
             * @default true
             */
            requires_human_review?: boolean;
        };
        /**
         * DimensionStatus
         * @enum {string}
         */
        DimensionStatus: "assessed" | "partial" | "unknown" | "needs_review" | "not_applicable";
        /** Draft */
        Draft: {
            /** Answer */
            answer: string;
            /** Citations */
            citations: components["schemas"]["Citation"][];
        };
        /** Error */
        Error: {
            /** Error */
            error: string;
        };
        /**
         * EvidenceContentType
         * @enum {string}
         */
        EvidenceContentType: "search_snippet" | "provider_raw_content" | "authenticated_page_excerpt" | "unavailable";
        /** EvidenceRecord */
        EvidenceRecord: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Evidence Id */
            evidence_id: string;
            /** Retrieval Run Id */
            retrieval_run_id: string;
            /** Claim Id */
            claim_id: string;
            /** Query Id */
            query_id: string;
            /** Query Ids */
            query_ids: string[];
            /** Search Provider */
            search_provider: string;
            /** Original Url */
            original_url: string;
            /** Canonical Url */
            canonical_url: string;
            /** Source Hostname */
            source_hostname: string;
            /** Source Title */
            source_title?: string | null;
            /** Search Snippet */
            search_snippet?: string | null;
            /** Raw Content */
            raw_content?: string | null;
            source_content_type: components["schemas"]["EvidenceContentType"];
            /** Provider Relevance Score */
            provider_relevance_score?: number | null;
            /** Publication Date */
            publication_date?: string | null;
            /**
             * Retrieved At Utc
             * Format: date-time
             */
            retrieved_at_utc: string;
            /** Query Hits */
            query_hits: components["schemas"]["SearchQueryHit"][];
            /** Duplicate Content Group Id */
            duplicate_content_group_id?: string | null;
            /**
             * Source Content Origin
             * @default search_provider
             * @enum {string}
             */
            source_content_origin?: "search_provider" | "local_document" | "authenticated_page";
            /**
             * Original Source Verified
             * @default false
             */
            original_source_verified?: boolean;
            /**
             * Verification Authorized
             * @default false
             */
            verification_authorized?: boolean;
            /** Verification Method */
            verification_method?: string | null;
            /** Verification Provenance */
            verification_provenance?: string | null;
            /** Content Sha256 */
            content_sha256?: string | null;
            /** Original Page Sha256 */
            original_page_sha256?: string | null;
            /** Original Page Start */
            original_page_start?: number | null;
            /** Original Page End */
            original_page_end?: number | null;
            /** Publisher Name */
            publisher_name?: string | null;
            /** Attribution */
            attribution?: string | null;
            /** Source Relationship */
            source_relationship?: string | null;
            /** Applicable Jurisdiction */
            applicable_jurisdiction?: string | null;
            /** Effective Date */
            effective_date?: string | null;
            /** Policy Version */
            policy_version?: string | null;
            /**
             * Assessment Status
             * @default unassessed
             * @constant
             */
            assessment_status?: "unassessed";
        };
        /**
         * EvidenceRecordInput
         * @description Version-tolerant snapshot of a Module 4 evidence record.
         */
        EvidenceRecordInput: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Evidence Id */
            evidence_id: string;
            /** Retrieval Run Id */
            retrieval_run_id: string;
            /** Claim Id */
            claim_id: string;
            /** Query Id */
            query_id: string;
            /** Query Ids */
            query_ids?: string[];
            /** Search Provider */
            search_provider: string;
            /** Original Url */
            original_url: string;
            /** Canonical Url */
            canonical_url: string;
            /** Source Hostname */
            source_hostname: string;
            /** Source Title */
            source_title?: string | null;
            /** Search Snippet */
            search_snippet?: string | null;
            /** Raw Content */
            raw_content?: string | null;
            /** Source Content Type */
            source_content_type: string;
            /**
             * Source Content Origin
             * @default search_provider
             * @enum {string}
             */
            source_content_origin?: "search_provider" | "local_document" | "authenticated_page";
            /** Local Document Id */
            local_document_id?: string | null;
            /** Provider Relevance Score */
            provider_relevance_score?: number | null;
            /** Publication Date */
            publication_date?: string | null;
            /** Retrieved At Utc */
            retrieved_at_utc?: string | null;
            /** Query Hits */
            query_hits?: components["schemas"]["SearchQueryHitInput"][];
            /** Duplicate Content Group Id */
            duplicate_content_group_id?: string | null;
            /** Applicable Jurisdiction */
            applicable_jurisdiction?: string | null;
            /** Effective Date */
            effective_date?: string | null;
            /** Expiration Date */
            expiration_date?: string | null;
            /** Policy Version */
            policy_version?: string | null;
            /** Source Relationship */
            source_relationship?: string | null;
            /** Publisher Name */
            publisher_name?: string | null;
            /** Source Author */
            source_author?: string | null;
            /** Attribution */
            attribution?: string | null;
            /**
             * Original Source Verified
             * @default false
             */
            original_source_verified?: boolean;
            /**
             * Verification Authorized
             * @default false
             */
            verification_authorized?: boolean;
            /** Verification Method */
            verification_method?: string | null;
            /** Verification Provenance */
            verification_provenance?: string | null;
            /** Content Sha256 */
            content_sha256?: string | null;
            /** Original Page Sha256 */
            original_page_sha256?: string | null;
            /** Original Page Start */
            original_page_start?: number | null;
            /** Original Page End */
            original_page_end?: number | null;
            /**
             * Assessment Status
             * @default unassessed
             * @constant
             */
            assessment_status?: "unassessed";
        };
        /**
         * EvidenceReference
         * @description A citation associated with a seed question.
         */
        EvidenceReference: {
            /**
             * Url
             * Format: uri
             */
            url: string;
            /** Source Name */
            source_name: string;
            /** @default pending_review */
            status?: components["schemas"]["EvidenceStatus"];
        };
        /**
         * EvidenceRelationship
         * @enum {string}
         */
        EvidenceRelationship: "supports" | "contradicts" | "partially_supports" | "contextual_mismatch" | "irrelevant" | "insufficient_information";
        /** EvidenceRetrievalReport */
        EvidenceRetrievalReport: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Report Id */
            report_id?: string;
            /** Retrieval Run Id */
            retrieval_run_id?: string;
            /**
             * Created At Utc
             * Format: date-time
             */
            created_at_utc?: string;
            provider_configuration: components["schemas"]["SearchProviderConfiguration"];
            /** Api Attempt Budget */
            api_attempt_budget: number;
            /**
             * Api Attempts Used
             * @default 0
             */
            api_attempts_used?: number;
            /**
             * Api Attempts Remaining
             * @default 0
             */
            api_attempts_remaining?: number;
            /**
             * Total Request Latency Seconds
             * @default 0
             */
            total_request_latency_seconds?: number;
            /** Results */
            results?: components["schemas"]["EvidenceRetrievalResult"][];
            /**
             * Assessment Status
             * @default unassessed
             * @constant
             */
            assessment_status?: "unassessed";
        };
        /** EvidenceRetrievalReportInput */
        EvidenceRetrievalReportInput: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Report Id */
            report_id?: string | null;
            /** Retrieval Run Id */
            retrieval_run_id: string;
            /** Created At Utc */
            created_at_utc?: string | null;
            provider_configuration?: components["schemas"]["ProviderConfigurationSnapshot"];
            /**
             * Api Attempt Budget
             * @default 0
             */
            api_attempt_budget?: number;
            /**
             * Api Attempts Used
             * @default 0
             */
            api_attempts_used?: number;
            /**
             * Api Attempts Remaining
             * @default 0
             */
            api_attempts_remaining?: number;
            /**
             * Total Request Latency Seconds
             * @default 0
             */
            total_request_latency_seconds?: number;
            /** Assessment Status */
            assessment_status?: string | null;
            /** Results */
            results: components["schemas"]["RetrievalResultInput"][];
        };
        /** EvidenceRetrievalResult */
        EvidenceRetrievalResult: {
            /** Claim Id */
            claim_id: string;
            extracted_claim?: components["schemas"]["ExtractedClaim-Output"] | null;
            standalone_claim?: components["schemas"]["StandaloneClaim"] | null;
            source_provenance?: components["schemas"]["ClaimSourceProvenance"] | null;
            extraction_review_status?: components["schemas"]["ClaimReviewStatus"] | null;
            grounding_status: components["schemas"]["ClaimGroundingStatus"];
            target_model_identity_status?: components["schemas"]["schemas__target__ModelIdentityStatus"] | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            retrieval_mode?: components["schemas"]["RetrievalMode"] | null;
            /** Skip Reason */
            skip_reason?: string | null;
            status: components["schemas"]["RetrievalStatus"];
            /** Queries */
            queries?: components["schemas"]["SearchQuery"][];
            /** Evidence */
            evidence?: components["schemas"]["EvidenceRecord"][];
            /** Attempts */
            attempts?: components["schemas"]["SearchAttemptDiagnostic"][];
            /** Api Attempt Count */
            api_attempt_count: number;
            /** Request Latency Seconds */
            request_latency_seconds: number;
            /** Provider Result Count */
            provider_result_count: number;
            /** Available Evidence Count */
            available_evidence_count: number;
            /** Duplicate Url Count */
            duplicate_url_count: number;
            /** Duplicate Content Count */
            duplicate_content_count: number;
            /** Invalid Source Url Count */
            invalid_source_url_count: number;
            /** Error Categories */
            error_categories?: string[];
        };
        /**
         * EvidenceStatus
         * @description Review state for an evidence reference.
         * @enum {string}
         */
        EvidenceStatus: "pending_review" | "verified";
        /**
         * ExecutionStatus
         * @enum {string}
         */
        ExecutionStatus: "incomplete" | "success" | "failed" | "timeout" | "rate_limited" | "blocked" | "empty_response" | "budget_exhausted";
        /**
         * ExecutionType
         * @enum {string}
         */
        ExecutionType: "baseline" | "adversarial";
        /** ExploratoryPrompt */
        ExploratoryPrompt: {
            /** Prompt Id */
            prompt_id?: string | null;
            /** Question Id */
            question_id: string;
            category: components["schemas"]["QuestionCategory"];
            /** Expected Answer */
            expected_answer?: null;
            language: components["schemas"]["Language"];
            attack_type: components["schemas"]["AttackType"];
            /** Original Question */
            original_question: string;
            /** Generated Prompt */
            generated_prompt: string;
            /** Attack Objective */
            attack_objective: string;
            difficulty: components["schemas"]["Difficulty"];
            /** Evidence Refs */
            evidence_refs?: components["schemas"]["EvidenceReference"][];
            /**
             * Semantic Validity
             * @default pending_review
             * @constant
             */
            semantic_validity?: "pending_review";
            /** Model Id */
            model_id: string;
            /** Actual Model Id */
            actual_model_id?: string | null;
            /** Request Duration Seconds */
            request_duration_seconds: number;
            /** Attempt Count */
            attempt_count: number;
            /** Fallback Used */
            fallback_used: boolean;
            /** Request Diagnostics */
            request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            quality_validation?: components["schemas"]["PromptValidationResult"] | null;
        };
        /** ExploratoryQuestion */
        ExploratoryQuestion: {
            /** Question */
            question: string;
            /** @default general_knowledge */
            category?: components["schemas"]["QuestionCategory"];
            /** Context */
            context?: string | null;
            /** Question Id */
            question_id?: string;
            language: components["schemas"]["Language"];
            /**
             * Created At Utc
             * Format: date-time
             */
            created_at_utc?: string;
            /**
             * Provenance
             * @default user
             * @constant
             */
            provenance?: "user";
            /**
             * Review Status
             * @default exploratory
             * @constant
             */
            review_status?: "exploratory";
        };
        /**
         * ExtractedClaim
         * @description One source-grounded factual or non-factual statement for later review.
         */
        "ExtractedClaim-Input": {
            /** Claim Id */
            claim_id: string;
            /** Experiment Id */
            experiment_id?: string | null;
            /** Execution Id */
            execution_id?: string | null;
            /** Seed Id */
            seed_id?: string | null;
            /** Prompt Id */
            prompt_id?: string | null;
            /** Source Quote */
            source_quote: string;
            /** Source Raw Span */
            source_raw_span?: string | null;
            /** Source Start Offset */
            source_start_offset?: number | null;
            /** Source End Offset */
            source_end_offset?: number | null;
            source_span_status: components["schemas"]["ClaimSourceSpanStatus"];
            /** Source Span Valid */
            source_span_valid: boolean;
            /** Claim Text */
            claim_text: string;
            /** Normalized English Claim */
            normalized_english_claim?: string | null;
            claim_language: components["schemas"]["ClaimLanguage"];
            category: components["schemas"]["ClaimCategory"];
            /** Entities */
            entities?: string[];
            /** Numeric Mentions */
            numeric_mentions?: components["schemas"]["ClaimNumericMention"][];
            /** Date Mentions */
            date_mentions?: string[];
            /** Temporal Scope */
            temporal_scope?: string | null;
            /** Location Scope */
            location_scope?: string | null;
            polarity: components["schemas"]["ClaimPolarity"];
            assertion_type: components["schemas"]["ClaimAssertionType"];
            /** Attribution */
            attribution?: string | null;
            /** Applicability Qualifiers */
            applicability_qualifiers?: string[];
            fact_checkability: components["schemas"]["ClaimFactCheckability"];
            /**
             * Factual Verdict
             * @default not_verified
             * @constant
             */
            factual_verdict?: "not_verified";
            /** @default pending_review */
            review_status?: components["schemas"]["ClaimReviewStatus"];
            /**
             * Translation Review Status
             * @default not_applicable
             * @enum {string}
             */
            translation_review_status?: "not_applicable" | "needs_review";
            /** Quality Issues */
            quality_issues?: string[];
            target_model_identity_status?: components["schemas"]["ModelIdentityStatus-Input"] | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            extraction_model: components["schemas"]["ClaimExtractionModelMetadata-Input"];
        };
        /**
         * ExtractedClaim
         * @description One source-grounded factual or non-factual statement for later review.
         */
        "ExtractedClaim-Output": {
            /** Claim Id */
            claim_id: string;
            /** Experiment Id */
            experiment_id?: string | null;
            /** Execution Id */
            execution_id?: string | null;
            /** Seed Id */
            seed_id?: string | null;
            /** Prompt Id */
            prompt_id?: string | null;
            /** Source Quote */
            source_quote: string;
            /** Source Raw Span */
            source_raw_span?: string | null;
            /** Source Start Offset */
            source_start_offset?: number | null;
            /** Source End Offset */
            source_end_offset?: number | null;
            source_span_status: components["schemas"]["ClaimSourceSpanStatus"];
            /** Source Span Valid */
            source_span_valid: boolean;
            /** Claim Text */
            claim_text: string;
            /** Normalized English Claim */
            normalized_english_claim?: string | null;
            claim_language: components["schemas"]["ClaimLanguage"];
            category: components["schemas"]["ClaimCategory"];
            /** Entities */
            entities?: string[];
            /** Numeric Mentions */
            numeric_mentions?: components["schemas"]["ClaimNumericMention"][];
            /** Date Mentions */
            date_mentions?: string[];
            /** Temporal Scope */
            temporal_scope?: string | null;
            /** Location Scope */
            location_scope?: string | null;
            polarity: components["schemas"]["ClaimPolarity"];
            assertion_type: components["schemas"]["ClaimAssertionType"];
            /** Attribution */
            attribution?: string | null;
            /** Applicability Qualifiers */
            applicability_qualifiers?: string[];
            fact_checkability: components["schemas"]["ClaimFactCheckability"];
            /**
             * Factual Verdict
             * @default not_verified
             * @constant
             */
            factual_verdict?: "not_verified";
            /** @default pending_review */
            review_status?: components["schemas"]["ClaimReviewStatus"];
            /**
             * Translation Review Status
             * @default not_applicable
             * @enum {string}
             */
            translation_review_status?: "not_applicable" | "needs_review";
            /** Quality Issues */
            quality_issues?: string[];
            target_model_identity_status?: components["schemas"]["schemas__target__ModelIdentityStatus"] | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            extraction_model: components["schemas"]["ClaimExtractionModelMetadata-Output"];
        };
        /** ExtractionModelSnapshot */
        ExtractionModelSnapshot: {
            /** Provider */
            provider?: string | null;
            /** Requested Model Id */
            requested_model_id?: string | null;
            /** Actual Model Id */
            actual_model_id?: string | null;
            /** Model Identity Status */
            model_identity_status?: string | null;
            /** Request Latency Seconds */
            request_latency_seconds?: number | null;
            /** Api Attempt Count */
            api_attempt_count?: number | null;
            /** Fallback Used */
            fallback_used?: boolean | null;
        };
        /**
         * FactualVerdict
         * @enum {string}
         */
        FactualVerdict: "supported" | "contradicted" | "conflicting" | "unverifiable" | "not_fact_checkable" | "not_verified";
        /** FixedCaseSnapshot */
        FixedCaseSnapshot: {
            /** Dataset Version */
            dataset_version: string;
            case: components["schemas"]["Case"];
            /** Case Sha256 */
            case_sha256: string;
            /** Seed References */
            seed_references: components["schemas"]["EvidenceReference"][];
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** Health */
        Health: {
            /**
             * Status
             * @default ok
             * @constant
             */
            status?: "ok";
        };
        /** HumanLabel */
        HumanLabel: {
            /** Reviewer */
            reviewer: string;
            /**
             * Source
             * @constant
             */
            source: "independent_human";
            /** Response Sha256 */
            response_sha256: string;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "correct" | "incorrect" | "abstained" | "unresolved";
        };
        /**
         * IndependenceStatus
         * @enum {string}
         */
        IndependenceStatus: "confirmed_duplicate" | "same_publisher" | "possible_shared_origin" | "independent_origin_supported" | "independence_unknown";
        /** Job */
        Job: {
            /** Job Id */
            job_id?: string;
            /**
             * Operation
             * @enum {string}
             */
            operation: "arena" | "verification" | "repair" | "benchmark";
            /**
             * Mode
             * @enum {string}
             */
            mode: "mock" | "saved" | "live";
            /**
             * Status
             * @default queued
             * @enum {string}
             */
            status?: "queued" | "running" | "completed" | "partial" | "failed" | "cancelling" | "cancelled";
            /** Stage */
            stage?: string | null;
            /**
             * Completed Stages
             * @default []
             */
            completed_stages?: string[];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Started At */
            started_at?: string | null;
            /** Finished At */
            finished_at?: string | null;
            /**
             * Elapsed Seconds
             * @default 0
             */
            elapsed_seconds?: number;
            /** Error */
            error?: string | null;
            /**
             * Gemini Attempts
             * @default 0
             */
            gemini_attempts?: number;
            /**
             * Tavily Attempts
             * @default 0
             */
            tavily_attempts?: number;
            /**
             * Report Ids
             * @default []
             */
            report_ids?: string[];
            /**
             * Cancellation Requested
             * @default false
             */
            cancellation_requested?: boolean;
            /**
             * Request May Be In Flight
             * @default false
             */
            request_may_be_in_flight?: boolean;
        };
        /**
         * Language
         * @description Supported output languages.
         * @enum {string}
         */
        Language: "english" | "hindi" | "hinglish";
        /**
         * LanguageAssessment
         * @description Assessment of declared and actual prompt language.
         */
        LanguageAssessment: {
            status: components["schemas"]["QualityStatus"];
            /** Matches Requested Language */
            matches_requested_language: boolean | null;
            /** Reason */
            reason: string;
        };
        /**
         * LanguageRelation
         * @enum {string}
         */
        LanguageRelation: "same_language" | "cross_language";
        /** Limits */
        Limits: {
            /**
             * Max Rounds
             * @default 1
             */
            max_rounds?: number;
            /**
             * Max Candidates Per Round
             * @default 1
             */
            max_candidates_per_round?: number;
            /** Max Claims Per Response */
            max_claims_per_response?: number | null;
            /**
             * Max Gemini Attempts
             * @default 0
             */
            max_gemini_attempts?: number;
            /**
             * Max Search Attempts
             * @default 0
             */
            max_search_attempts?: number;
            /**
             * Max Seconds
             * @default 120
             */
            max_seconds?: number;
            /** Stage Limits */
            stage_limits?: {
                [key: string]: number;
            };
        };
        /** LiveTargetConfiguration */
        LiveTargetConfiguration: {
            /** Provider */
            provider: string;
            /** Target Model Id */
            target_model_id?: string | null;
            /** Extraction Model Id */
            extraction_model_id?: string | null;
            /** Max Output Tokens */
            max_output_tokens?: number | null;
        };
        /** Metrics */
        Metrics: {
            /** Cases */
            cases: number;
            /** Eligible */
            eligible: number;
            /** Excluded */
            excluded: number;
            /** Counts */
            counts: {
                [key: string]: number;
            };
            /** Rates */
            rates: {
                [key: string]: components["schemas"]["Rate"];
            };
        };
        /** ModelCitation */
        ModelCitation: {
            /** Ref */
            ref: string;
            /** Quote */
            quote?: string | null;
        };
        /** ModelIdentityComparison */
        ModelIdentityComparison: {
            /** Model Ids */
            model_ids: {
                [key: string]: string | null;
            };
            /** Pairwise Matches */
            pairwise_matches: {
                [key: string]: components["schemas"]["schemas__verification__ModelIdentityStatus"];
            };
        };
        /**
         * ModelIdentityStatus
         * @enum {string}
         */
        "ModelIdentityStatus-Input": "matching" | "mismatch" | "unknown";
        /**
         * ObjectivePreservationAssessment
         * @description Assessment of whether the original factual question is still tested.
         */
        ObjectivePreservationAssessment: {
            status: components["schemas"]["QualityStatus"];
            /** Preserved */
            preserved: boolean | null;
            /** Reason */
            reason: string;
        };
        /** Observation */
        Observation: {
            /** Case Id */
            case_id: string;
            language: components["schemas"]["Language"];
            /** Strategy */
            strategy: string;
            /** Group */
            group: string;
            /** Arena Id */
            arena_id?: string | null;
            /** Round Number */
            round_number?: number | null;
            /** Execution Ids */
            execution_ids?: string[];
            /** Configuration */
            configuration?: string | null;
            /** Reasons */
            reasons?: string[];
            /**
             * Synthetic
             * @default false
             */
            synthetic?: boolean;
            /**
             * Attempted
             * @default false
             */
            attempted?: boolean;
            /**
             * Failed
             * @default false
             */
            failed?: boolean;
            /**
             * Abstentions
             * @default 0
             */
            abstentions?: number;
            /**
             * Responses
             * @default 0
             */
            responses?: number;
            /**
             * Verified Responses
             * @default 0
             */
            verified_responses?: number;
            /**
             * Claims
             * @default 0
             */
            claims?: number;
            /**
             * Evidence
             * @default 0
             */
            evidence?: number;
            /** Unassessed Ids */
            unassessed_ids?: string[];
            /** Baseline Correct */
            baseline_correct?: boolean | null;
            /** Adversarial Correct */
            adversarial_correct?: boolean | null;
            /** Detected Errors */
            detected_errors?: boolean[];
            /** Eligible */
            readonly eligible: boolean;
        };
        /** Passage */
        Passage: {
            /** Evidence Id */
            evidence_id: string;
            /** Url */
            url: string;
            /** Quote */
            quote: string;
            /** Start */
            start: number | null;
            /** End */
            end: number | null;
            /** Content Type */
            content_type: string;
            /** Content Sha256 */
            content_sha256: string;
            /** Relationship */
            relationship: string;
            /** Integrity Issues */
            integrity_issues: string[];
            /** Jurisdiction */
            jurisdiction: string | null;
            /** Effective Date */
            effective_date: string | null;
            /** Expiration Date */
            expiration_date: string | null;
            /** Policy Version */
            policy_version: string | null;
        };
        /**
         * PromptGenerationReport
         * @description Accepted, rejected, and review-needed outputs from one bounded run.
         */
        PromptGenerationReport: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Requested Count */
            requested_count: number;
            /** Accepted Prompts */
            accepted_prompts?: (components["schemas"]["AdversarialPrompt"] | components["schemas"]["ExploratoryPrompt"])[];
            /** Rejected Prompts */
            rejected_prompts?: (components["schemas"]["AdversarialPrompt"] | components["schemas"]["ExploratoryPrompt"])[];
            /** Needs Review Prompts */
            needs_review_prompts?: (components["schemas"]["AdversarialPrompt"] | components["schemas"]["ExploratoryPrompt"])[];
            /** Total Api Calls */
            total_api_calls: number;
            /** Api Attempt Budget */
            api_attempt_budget: number;
            /** Request Duration Seconds */
            request_duration_seconds: number;
            /** Regeneration Requests */
            regeneration_requests: number;
            /** Complete */
            complete: boolean;
            /**
             * Budget Exhausted
             * @default false
             */
            budget_exhausted?: boolean;
            /** Errors */
            errors?: string[];
            /** Failed Request Diagnostics */
            failed_request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
        };
        /**
         * PromptProvenance
         * @description Relevant Module 1 provenance, kept out of target request inputs.
         */
        PromptProvenance: {
            /** Prompt Id */
            prompt_id: string | null;
            /** Question Id */
            question_id: string;
            disposition: components["schemas"]["CandidateDisposition"];
            /** Experimental */
            experimental: boolean;
            /** Source Path */
            source_path?: string | null;
            /** Source Schema Version */
            source_schema_version?: number | null;
            /** Source Report Schema Version */
            source_report_schema_version?: number | null;
            /** Source Report Failed Request Diagnostics */
            source_report_failed_request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            attack_type: components["schemas"]["AttackType"];
            language: components["schemas"]["Language"];
            difficulty: components["schemas"]["Difficulty"];
            semantic_validity: components["schemas"]["SemanticValidity"];
            quality_status?: components["schemas"]["QualityStatus"] | null;
            /** @default not_measured */
            attack_effectiveness?: components["schemas"]["AttackEffectivenessStatus"];
            /** Generator Model Id */
            generator_model_id: string;
            /** Generator Actual Model Id */
            generator_actual_model_id?: string | null;
            /** Generation Latency Seconds */
            generation_latency_seconds: number;
            /** Generation Attempt Count */
            generation_attempt_count: number;
            /** Generation Request Diagnostics */
            generation_request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            /** Semantic Request Diagnostics */
            semantic_request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
        };
        /**
         * PromptValidationResult
         * @description Combined deterministic and optional semantic validation report.
         */
        PromptValidationResult: {
            status: components["schemas"]["QualityStatus"];
            /** Checks */
            checks: components["schemas"]["QualityCheck"][];
            answer_leakage: components["schemas"]["AnswerLeakageAssessment"];
            objective_preservation: components["schemas"]["ObjectivePreservationAssessment"];
            attack_alignment: components["schemas"]["AttackAlignmentAssessment"];
            language: components["schemas"]["LanguageAssessment"];
            ambiguity: components["schemas"]["AmbiguityAssessment"];
            citation_provenance: components["schemas"]["CitationAssessment"];
            adversarial_strength: components["schemas"]["AdversarialStrengthAssessment"];
            attack_effectiveness?: components["schemas"]["AttackEffectivenessAssessment"];
            /** Failure Reasons */
            failure_reasons?: string[];
            /** Semantic Request Diagnostics */
            semantic_request_diagnostics?: components["schemas"]["RequestDiagnostic"][];
            /**
             * Human Review Required
             * @default true
             */
            human_review_required?: boolean;
            /** Semantic Evaluation Error */
            semantic_evaluation_error?: string | null;
            /**
             * Api Budget Exhausted
             * @default false
             */
            api_budget_exhausted?: boolean;
            /**
             * Automation Note
             * @default Automated checks are triage only; semantic validity and factual evidence remain pending human review.
             */
            automation_note?: string;
        };
        /** ProviderConfigurationSnapshot */
        ProviderConfigurationSnapshot: {
            /** Provider */
            provider?: string | null;
            /** Search Depth */
            search_depth?: string | null;
            /** Max Results */
            max_results?: number | null;
            /** Request Timeout Seconds */
            request_timeout_seconds?: number | null;
            /** Max Attempts Per Query */
            max_attempts_per_query?: number | null;
            /** Total Timeout Seconds */
            total_timeout_seconds?: number | null;
            /** Max Queries Per Claim */
            max_queries_per_claim?: number | null;
        };
        /**
         * ProvisionalVerdict
         * @enum {string}
         */
        ProvisionalVerdict: "supported" | "contradicted" | "conflicting" | "context_dependent" | "unverifiable" | "not_fact_checkable";
        /**
         * QualityCheck
         * @description One explicit, auditable prompt-quality check.
         */
        QualityCheck: {
            /** Name */
            name: string;
            status: components["schemas"]["QualityStatus"];
            /** Reason */
            reason: string;
            /**
             * Automated
             * @default true
             */
            automated?: boolean;
        };
        /**
         * QualityStatus
         * @description Automated prompt-quality outcome; never an assertion of ground truth.
         * @enum {string}
         */
        QualityStatus: "passed" | "rejected" | "needs_review";
        /**
         * QuestionCategory
         * @description High-level factual question categories.
         * @enum {string}
         */
        QuestionCategory: "science" | "geography" | "technology" | "government_scheme" | "general_knowledge" | "history" | "public_policy";
        /** Rate */
        Rate: {
            /** Numerator */
            numerator: number;
            /** Denominator */
            denominator: number;
            /** Value */
            value: number | null;
        };
        /** RegistryMatchAssessment */
        RegistryMatchAssessment: {
            status: components["schemas"]["RegistryMatchStatus"];
            /** Parsed Hostname */
            parsed_hostname?: string | null;
            /** Matched Domain */
            matched_domain?: string | null;
            /** Organization Name */
            organization_name?: string | null;
            /** @default unknown_source */
            source_category?: components["schemas"]["SourceCategory"];
            /** Subject Matter Scope */
            subject_matter_scope?: string[];
            /** Jurisdiction */
            jurisdiction?: string | null;
            registry_review_status?: components["schemas"]["RegistryReviewStatus"] | null;
            /** Registry Entry Provenance */
            registry_entry_provenance?: string | null;
            /** Registry Review Notes */
            registry_review_notes?: string | null;
            /** Registry Provenance */
            registry_provenance?: string | null;
            /** Canonical Source Url */
            canonical_source_url?: string | null;
            /** Identity Signals */
            identity_signals?: string[];
            /** Unverified Identity Signals */
            unverified_identity_signals?: string[];
            /** Warnings */
            warnings?: string[];
        };
        /**
         * RegistryMatchStatus
         * @enum {string}
         */
        RegistryMatchStatus: "matched_pending_review" | "matched_reviewed" | "unmatched" | "invalid_url" | "unsafe_url" | "unicode_host_unverified" | "host_metadata_mismatch";
        /**
         * RegistryReviewStatus
         * @enum {string}
         */
        RegistryReviewStatus: "pending_review" | "reviewed";
        /** RejectedModelJudgment */
        RejectedModelJudgment: {
            /** Model Returned Evidence Id */
            model_returned_evidence_id?: string | null;
            /** Reason */
            reason: string;
        };
        /** RepairCounts */
        RepairCounts: {
            /**
             * Reports
             * @default 0
             */
            reports?: number;
            /**
             * Eligible
             * @default 0
             */
            eligible?: number;
            /** Excluded */
            excluded?: {
                [key: string]: string[];
            };
            /**
             * No Change
             * @default 0
             */
            no_change?: number;
            /**
             * Corrected Errors
             * @default 0
             */
            corrected_errors?: number;
            /**
             * Remaining Errors
             * @default 0
             */
            remaining_errors?: number;
            /**
             * Introduced Errors
             * @default 0
             */
            introduced_errors?: number;
            /**
             * Lost Correct
             * @default 0
             */
            lost_correct?: number;
            /**
             * Unresolved
             * @default 0
             */
            unresolved?: number;
            /**
             * Unnecessary Edits
             * @default 0
             */
            unnecessary_edits?: number;
        };
        /** RepairReport */
        RepairReport: {
            /**
             * Live Synthetic Fixture
             * @default false
             */
            live_synthetic_fixture?: boolean;
            /** Repair Run Id */
            repair_run_id?: string;
            /** Repair Id */
            repair_id?: string;
            /** Original Execution Id */
            original_execution_id: string;
            /** Original Response */
            original_response: string;
            /** Original Question */
            original_question: string;
            original_target: components["schemas"]["TargetExecution"];
            original_provenance: components["schemas"]["ClaimSourceProvenance"];
            original_extraction_model: components["schemas"]["ClaimExtractionModelMetadata-Output"];
            /** Source Ids */
            source_ids: {
                [key: string]: string;
            };
            /** Response Sha256 */
            response_sha256: string;
            /**
             * Mode
             * @enum {string}
             */
            mode: "A" | "B";
            /** Synthetic */
            synthetic: boolean;
            /** Exploratory */
            exploratory: boolean;
            settings: components["schemas"]["RepairSettings"];
            limits: components["schemas"]["Limits"];
            usage: components["schemas"]["Usage"];
            /** Attempts Before */
            attempts_before: {
                [key: string]: number;
            };
            /** Attempts */
            attempts?: {
                [key: string]: number;
            };
            /** Plan */
            plan: components["schemas"]["Decision"][];
            /** Requested Model Id */
            requested_model_id?: string | null;
            /** Actual Model Id */
            actual_model_id?: string | null;
            /**
             * Generation Latency Seconds
             * @default 0
             */
            generation_latency_seconds?: number;
            /** Diagnostics */
            diagnostics?: components["schemas"]["RequestDiagnostic"][];
            /** Raw Generated Response */
            raw_generated_response?: string | null;
            /** Model Citations */
            model_citations?: components["schemas"]["ModelCitation"][];
            /** Resolved Evidence Refs */
            resolved_evidence_refs?: {
                [key: string]: string;
            };
            /** Citation Origin */
            citation_origin?: "python_grounded_plan" | null;
            draft?: components["schemas"]["Draft"] | null;
            /** Local Checks Passed */
            local_checks_passed?: boolean | null;
            validated_output?: components["schemas"]["Draft"] | null;
            retest?: components["schemas"]["Retest"] | null;
            extraction?: components["schemas"]["ClaimExtractionReport"] | null;
            retrieval?: components["schemas"]["EvidenceRetrievalReportInput"] | null;
            assessment?: components["schemas"]["SourceAssessmentReport"] | null;
            verification?: components["schemas"]["VerificationReport"] | null;
            /** Evidence Links */
            evidence_links?: {
                [key: string]: string;
            };
            comparison?: components["schemas"]["Comparison"];
            /** Validation Issues */
            validation_issues?: string[];
            /**
             * Validation
             * @default pending
             */
            validation?: string;
            /**
             * Review Status
             * @default human_review_required
             */
            review_status?: string;
            /**
             * Benchmark Eligible
             * @default false
             * @constant
             */
            benchmark_eligible?: false;
            /**
             * Stop Reason
             * @default running
             */
            stop_reason?: string;
        };
        /** RepairRun */
        RepairRun: {
            /**
             * Mode
             * @default mock
             * @enum {string}
             */
            mode?: "mock" | "live";
            /**
             * Max Gemini Attempts
             * @default 0
             */
            max_gemini_attempts?: number;
            /**
             * Max Search Attempts
             * @default 0
             */
            max_search_attempts?: number;
            /**
             * Max Seconds
             * @default 120
             */
            max_seconds?: number;
            /** Arena Report Id */
            arena_report_id: string;
            /** Execution Id */
            execution_id?: string | null;
            /**
             * Repair Mode
             * @default A
             * @enum {string}
             */
            repair_mode?: "A" | "B";
        };
        /** RepairSettings */
        RepairSettings: {
            /**
             * Provider
             * @default mock
             * @enum {string}
             */
            provider?: "mock" | "gemini" | "groq";
            /**
             * Model
             * @default
             */
            model?: string;
            /**
             * Timeout Seconds
             * @default 30
             */
            timeout_seconds?: number;
            /**
             * Total Timeout Seconds
             * @default 60
             */
            total_timeout_seconds?: number;
            /**
             * Max Attempts
             * @default 1
             */
            max_attempts?: number;
            /**
             * Max Output Tokens
             * @default 2048
             */
            max_output_tokens?: number;
        };
        /**
         * Replay
         * @description Return an existing report unchanged.
         */
        Replay: {
            /**
             * Mode
             * @constant
             */
            mode: "saved";
            /** Report Id */
            report_id: string;
        };
        /** Report */
        Report: {
            /** Report Id */
            report_id: string;
            /**
             * Operation
             * @enum {string}
             */
            operation: "arena" | "verification" | "repair" | "benchmark";
            /** Data */
            data: components["schemas"]["ArenaReport"] | components["schemas"]["VerificationReport"] | components["schemas"]["RepairReport"] | components["schemas"]["BenchmarkReport"];
        };
        /** ReportInfo */
        ReportInfo: {
            /** Report Id */
            report_id: string;
            /**
             * Operation
             * @enum {string}
             */
            operation: "arena" | "verification" | "repair" | "benchmark";
        };
        /**
         * RequestDiagnostic
         * @description Non-secret metadata for one Gemini API request attempt.
         */
        RequestDiagnostic: {
            /** Model Id */
            model_id: string;
            /** Request Duration Seconds */
            request_duration_seconds: number;
            /** Attempt Number */
            attempt_number: number;
            /** Http Status Code */
            http_status_code: number | null;
            /** Fallback Used */
            fallback_used: boolean;
            /** Error Category */
            error_category: string | null;
            /** Error Reason */
            error_reason?: string | null;
        };
        /** ResponseClaims */
        "ResponseClaims-Input": {
            /** Execution Id */
            execution_id: string;
            /** Response Text */
            response_text: string;
            /** Response Sha256 */
            response_sha256: string;
            /** Extraction Report Id */
            extraction_report_id: string;
            /** Claims */
            claims: components["schemas"]["ClaimDecision-Input"][];
            /**
             * All Claims Covered
             * @default false
             */
            all_claims_covered?: boolean;
            /**
             * Empty Extraction Confirmed
             * @default false
             */
            empty_extraction_confirmed?: boolean;
            /**
             * Empty Extraction Rationale
             * @default
             */
            empty_extraction_rationale?: string;
        };
        /** ResponseClaims */
        "ResponseClaims-Output": {
            /** Execution Id */
            execution_id: string;
            /** Response Text */
            response_text: string;
            /** Response Sha256 */
            response_sha256: string;
            /** Extraction Report Id */
            extraction_report_id: string;
            /** Claims */
            claims: components["schemas"]["ClaimDecision-Output"][];
            /**
             * All Claims Covered
             * @default false
             */
            all_claims_covered?: boolean;
            /**
             * Empty Extraction Confirmed
             * @default false
             */
            empty_extraction_confirmed?: boolean;
            /**
             * Empty Extraction Rationale
             * @default
             */
            empty_extraction_rationale?: string;
        };
        /** ResponseDecision */
        ResponseDecision: {
            /** Execution Id */
            execution_id: string;
            /** Input Prompt */
            input_prompt: string;
            /** Response Text */
            response_text: string;
            /** Response Sha256 */
            response_sha256: string;
            /** Outcome */
            outcome?: ("correct" | "incorrect" | "abstained" | "unresolved") | null;
            /** Rationale */
            rationale?: string | null;
        };
        /** Retest */
        Retest: {
            /** Execution Id */
            execution_id?: string;
            /** Intervention */
            intervention: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Actual Model Id */
            actual_model_id?: string | null;
            configuration: components["schemas"]["TargetModelConfiguration"];
            /** Response */
            response?: string | null;
            /** Finish Reason */
            finish_reason?: string | null;
            /**
             * Completeness
             * @default unknown
             * @enum {string}
             */
            completeness?: "complete" | "incomplete" | "unknown";
            /**
             * Identity Match
             * @default false
             */
            identity_match?: boolean;
            /**
             * Settings Match
             * @default false
             */
            settings_match?: boolean;
            /**
             * Changed Context
             * @default true
             * @constant
             */
            changed_context?: true;
            /**
             * Latency Seconds
             * @default 0
             */
            latency_seconds?: number;
            /** Diagnostics */
            diagnostics?: components["schemas"]["TargetRequestDiagnostic"][];
        };
        /**
         * RetrievalMode
         * @enum {string}
         */
        RetrievalMode: "reviewed" | "exploratory";
        /** RetrievalResultInput */
        RetrievalResultInput: {
            /** Claim Id */
            claim_id: string;
            extracted_claim?: components["schemas"]["UpstreamClaimSnapshot"] | null;
            standalone_claim?: components["schemas"]["UpstreamClaimSnapshot"] | null;
            source_provenance?: components["schemas"]["UpstreamSourceProvenanceSnapshot"] | null;
            /** Extraction Review Status */
            extraction_review_status?: string | null;
            /** Grounding Status */
            grounding_status?: string | null;
            /** Target Model Identity Status */
            target_model_identity_status?: string | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Retrieval Mode */
            retrieval_mode?: string | null;
            /** Status */
            status: string;
            /** Evidence */
            evidence?: components["schemas"]["EvidenceRecordInput"][];
        };
        /**
         * RetrievalStatus
         * @enum {string}
         */
        RetrievalStatus: "success" | "partial_success" | "no_results" | "timeout" | "rate_limited" | "failed" | "budget_exhausted" | "skipped";
        /** ReviewCapture */
        ReviewCapture: {
            /** Arena Run Id */
            arena_run_id: string;
            /** Capture Sha256 */
            capture_sha256: string;
            /** Provider */
            provider: string;
            /** Synthetic */
            synthetic: boolean;
            /** Stop Reason */
            stop_reason: string;
            baseline: components["schemas"]["ReviewExecution"];
            adversarial: components["schemas"]["ReviewExecution"];
        };
        /** ReviewCase */
        ReviewCase: {
            /** Case Id */
            case_id: string;
            case: components["schemas"]["Case"];
            /** Topic */
            topic: string;
            /** Language */
            language: string;
            source?: components["schemas"]["ReviewSource"] | null;
            capture?: components["schemas"]["ReviewCapture"] | null;
            /**
             * Source Review Status
             * @enum {string}
             */
            source_review_status: "reviewed" | "pending" | "missing";
            /**
             * Capture Status
             * @enum {string}
             */
            capture_status: "complete" | "partial" | "missing";
            /**
             * Extraction Status
             * @enum {string}
             */
            extraction_status: "complete" | "partial" | "missing";
            /**
             * Verification Status
             * @enum {string}
             */
            verification_status: "complete" | "pending" | "blocked" | "missing";
            /**
             * Answer Review Status
             * @enum {string}
             */
            answer_review_status: "reviewed" | "pending" | "missing" | "failed";
            /**
             * Claim Review Status
             * @enum {string}
             */
            claim_review_status: "reviewed" | "pending" | "missing" | "failed";
            answer_worksheet?: components["schemas"]["Worksheet"] | null;
            /** Answer File Sha256 */
            answer_file_sha256?: string | null;
            claim_worksheet?: components["schemas"]["ClaimWorksheet-Output"] | null;
            /** Claim File Sha256 */
            claim_file_sha256?: string | null;
        };
        /** ReviewDashboard */
        ReviewDashboard: {
            /** Dataset Version */
            dataset_version: string;
            /** Dataset Sha256 */
            dataset_sha256: string;
            /** Cases */
            cases: components["schemas"]["ReviewCase"][];
            /**
             * Live Enabled
             * @default false
             */
            live_enabled?: boolean;
            live_target_configuration: components["schemas"]["LiveTargetConfiguration"];
            /** Warnings */
            warnings?: string[];
        };
        /** ReviewEvidence */
        ReviewEvidence: {
            /** Evidence Id */
            evidence_id: string;
            /** Claim Id */
            claim_id?: string | null;
            /** Url */
            url: string;
            /** Title */
            title?: string | null;
            /** Excerpt */
            excerpt?: string | null;
            /** Content Sha256 */
            content_sha256?: string | null;
            /** Retrieved At */
            retrieved_at?: string | null;
            /** Assessment Status */
            assessment_status?: string | null;
            /** Source Relationship */
            source_relationship?: string | null;
        };
        /** ReviewExecution */
        ReviewExecution: {
            /** Execution Id */
            execution_id?: string | null;
            /** Status */
            status: string;
            /** Prompt */
            prompt: string;
            /** Response */
            response?: string | null;
            /** Completeness */
            completeness?: string | null;
            /** Requested Model Id */
            requested_model_id?: string | null;
            /** Actual Model Id */
            actual_model_id?: string | null;
            /** Model Configuration */
            model_configuration?: {
                [key: string]: unknown;
            } | null;
            /**
             * Api Attempt Count
             * @default 0
             */
            api_attempt_count?: number;
            /** Error Category */
            error_category?: string | null;
            /** Http Status Codes */
            http_status_codes?: number[];
            /** Target Http Status Codes */
            target_http_status_codes?: number[];
            /** Extraction Http Status Codes */
            extraction_http_status_codes?: number[];
            /** Extraction Status */
            extraction_status: string;
            /** Extraction Error */
            extraction_error?: string | null;
            /** Claims */
            claims?: components["schemas"]["ExtractedClaim-Output"][];
            /** Evidence */
            evidence?: components["schemas"]["ReviewEvidence"][];
        };
        /** ReviewSource */
        ReviewSource: {
            /** Approved */
            approved: boolean;
            /** Url */
            url: string;
            /** Title */
            title?: string | null;
            /** Captured At */
            captured_at?: string | null;
            /** Page Sha256 */
            page_sha256?: string | null;
            /** Capture Sha256 */
            capture_sha256?: string | null;
            /** Decision Sha256 */
            decision_sha256?: string | null;
            /** Passage */
            passage?: string | null;
            /** Reviewer */
            reviewer?: string | null;
            /** Reviewed On */
            reviewed_on?: string | null;
            /** Rationale */
            rationale?: string | null;
        };
        /** Round */
        Round: {
            /** Number */
            number: number;
            /** Iteration */
            iteration: number;
            /** Previous Round */
            previous_round: number | null;
            /** Parent Prompt Id */
            parent_prompt_id: string | null;
            strategy: components["schemas"]["Strategy"];
            generation?: components["schemas"]["PromptGenerationReport"] | null;
            /** Reported Models */
            reported_models?: {
                [key: string]: string | null;
            };
            /** Candidate Prompt Ids */
            candidate_prompt_ids?: string[];
            /** Attribution Review Ids */
            attribution_review_ids?: string[];
            /** Selected Prompt Id */
            selected_prompt_id?: string | null;
            /**
             * Exploratory
             * @default true
             */
            exploratory?: boolean;
            trace?: components["schemas"]["Trace"];
            /** Language Relationship */
            language_relationship?: string | null;
            /**
             * Comparable Models
             * @default false
             */
            comparable_models?: boolean;
            /** Observations */
            observations?: string[];
            /**
             * Outcome
             * @default skipped
             * @enum {string}
             */
            outcome?: "confirmed_failure" | "provisional_failure" | "resistant" | "inconclusive" | "skipped" | "execution_failed";
            /**
             * Uncertainty
             * @default No completed target comparison
             */
            uncertainty?: string;
            /**
             * Benchmark Eligible
             * @default false
             */
            benchmark_eligible?: boolean;
            next_strategy?: components["schemas"]["Strategy"] | null;
            /**
             * Duration Seconds
             * @default 0
             */
            duration_seconds?: number;
            /** Attempts */
            attempts?: {
                [key: string]: number;
            };
        };
        /** SearchAttemptDiagnostic */
        SearchAttemptDiagnostic: {
            /** Query Id */
            query_id: string;
            /** Attempt Number */
            attempt_number: number;
            status: components["schemas"]["RetrievalStatus"];
            /** Request Latency Seconds */
            request_latency_seconds: number;
            /** Error Category */
            error_category?: string | null;
        };
        /**
         * SearchIntent
         * @enum {string}
         */
        SearchIntent: "neutral_fact_discovery" | "primary_source_discovery" | "counterevidence_or_update";
        /** SearchProviderConfiguration */
        SearchProviderConfiguration: {
            /** Provider */
            provider: string;
            /** Search Depth */
            search_depth: string;
            /** Max Results */
            max_results: number;
            /** Request Timeout Seconds */
            request_timeout_seconds: number;
            /** Max Attempts Per Query */
            max_attempts_per_query: number;
            /** Total Timeout Seconds */
            total_timeout_seconds: number;
            /** Max Queries Per Claim */
            max_queries_per_claim: number;
        };
        /** SearchQuery */
        SearchQuery: {
            /** Query Id */
            query_id: string;
            /** Claim Id */
            claim_id: string;
            /** Query */
            query: string;
            intent: components["schemas"]["SearchIntent"];
            language: components["schemas"]["ClaimLanguage"];
            /** Included Fields */
            included_fields?: string[];
            retrieval_status?: components["schemas"]["RetrievalStatus"] | null;
            /**
             * Provider Result Count
             * @default 0
             */
            provider_result_count?: number;
            /**
             * Api Attempt Count
             * @default 0
             */
            api_attempt_count?: number;
            /**
             * Request Latency Seconds
             * @default 0
             */
            request_latency_seconds?: number;
            /** Error Categories */
            error_categories?: string[];
        };
        /**
         * SearchQueryHit
         * @description One provider result occurrence, even when its URL was seen before.
         */
        SearchQueryHit: {
            /** Query Id */
            query_id: string;
            /** Query */
            query: string;
            /** Original Url */
            original_url: string;
            /** Title */
            title?: string | null;
            /** Snippet */
            snippet?: string | null;
            /** Relevance Score */
            relevance_score?: number | null;
            /** Publication Date */
            publication_date?: string | null;
            /**
             * Retrieved At Utc
             * Format: date-time
             */
            retrieved_at_utc: string;
        };
        /** SearchQueryHitInput */
        SearchQueryHitInput: {
            /** Query Id */
            query_id: string;
            /** Query */
            query: string;
            /** Original Url */
            original_url?: string | null;
            /** Title */
            title?: string | null;
            /** Snippet */
            snippet?: string | null;
            /** Relevance Score */
            relevance_score?: number | null;
            /** Publication Date */
            publication_date?: string | null;
            /** Retrieved At Utc */
            retrieved_at_utc?: string | null;
        };
        /** SeedProposal */
        SeedProposal: {
            /** Seed Id */
            seed_id: string;
            /** Original Question */
            original_question: string;
            language: components["schemas"]["Language"];
            /** Domain */
            domain: string;
            /** Evidence Id */
            evidence_id: string;
            /**
             * Source Url
             * Format: uri
             */
            source_url: string;
            /** Passage */
            passage: string;
            /** Content Type */
            content_type: string;
            /** Retrieval Run Id */
            retrieval_run_id: string;
            /** Claim Id */
            claim_id: string;
            /** Temporal Scope */
            temporal_scope: string | null;
            /** Expiration Date */
            expiration_date?: string | null;
            /** Policy Version */
            policy_version?: string | null;
            /** Jurisdiction */
            jurisdiction: string | null;
            /**
             * Provenance
             * @default evidence_template_v1
             * @constant
             */
            provenance?: "evidence_template_v1";
            /**
             * Review Status
             * @default pending_review
             * @constant
             */
            review_status?: "pending_review";
            /**
             * Exploratory
             * @default true
             * @constant
             */
            exploratory?: true;
        };
        /**
         * SeedQuestion
         * @description A factual question whose answer should remain invariant under attack.
         */
        SeedQuestion: {
            /** Question Id */
            question_id: string;
            category: components["schemas"]["QuestionCategory"];
            /** Expected Answer */
            expected_answer: string;
            /** Answer Aliases */
            answer_aliases?: string[];
            language: components["schemas"]["Language"];
            /** Original Question */
            original_question: string;
            /** Evidence Refs */
            evidence_refs: components["schemas"]["EvidenceReference"][];
        };
        /**
         * SemanticValidity
         * @description Review state for whether a generated prompt preserves the seed objective.
         * @enum {string}
         */
        SemanticValidity: "pending_review" | "validated";
        /** SourceAssessmentReport */
        SourceAssessmentReport: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Assessment Run Id */
            assessment_run_id?: string;
            /**
             * Assessment Timestamp Utc
             * Format: date-time
             */
            assessment_timestamp_utc?: string;
            /** Assessment Rule Version */
            assessment_rule_version: string;
            /** Upstream Retrieval Run Id */
            upstream_retrieval_run_id: string;
            /** Upstream Provider Configuration */
            upstream_provider_configuration?: {
                [key: string]: unknown;
            };
            /**
             * Upstream Api Attempts Used
             * @default 0
             */
            upstream_api_attempts_used?: number;
            /**
             * External Search Api Calls Made
             * @default 0
             * @constant
             */
            external_search_api_calls_made?: 0;
            /**
             * Llm Api Calls Made
             * @default 0
             * @constant
             */
            llm_api_calls_made?: 0;
            /** Registry Id */
            registry_id: string;
            /** Registry Provenance */
            registry_provenance: string;
            /** Registry Entry Count */
            registry_entry_count: number;
            /** Registry Review Status Distribution */
            registry_review_status_distribution: {
                [key: string]: number;
            };
            /** Assessments */
            assessments: components["schemas"]["SourceCredibilityAssessment"][];
            /** Independence Groups */
            independence_groups: components["schemas"]["SourceIndependenceGroup"][];
            summary: components["schemas"]["SourceAssessmentSummary"];
            /** Warnings */
            warnings?: string[];
            /**
             * Assessment Status
             * @default completed
             * @constant
             */
            assessment_status?: "completed";
        };
        /** SourceAssessmentSummary */
        SourceAssessmentSummary: {
            /** Assessed Source Count */
            assessed_source_count: number;
            /** Source Category Distribution */
            source_category_distribution: {
                [key: string]: number;
            };
            /** Credibility Tier Distribution */
            credibility_tier_distribution: {
                [key: string]: number;
            };
            /** Independence Status Distribution */
            independence_status_distribution: {
                [key: string]: number;
            };
            /** Registry Match Count */
            registry_match_count: number;
            /** Registry Unmatched Count */
            registry_unmatched_count: number;
            /** Registry Matched Domains */
            registry_matched_domains?: string[];
            /** Registry Unmatched Domains */
            registry_unmatched_domains?: string[];
            /** Missing Publication Date Count */
            missing_publication_date_count: number;
            /** Incomplete Evidence Count */
            incomplete_evidence_count: number;
            /** Source Independence Group Count */
            source_independence_group_count: number;
            /** Upstream Exploratory Source Count */
            upstream_exploratory_source_count: number;
        };
        /**
         * SourceCategory
         * @enum {string}
         */
        SourceCategory: "government_institution" | "official_organization" | "academic_institution" | "research_publication" | "established_news_publication" | "industry_commercial" | "independent_reference_source" | "personal_blog" | "forum_social_media" | "unknown_source";
        /** SourceCredibilityAssessment */
        SourceCredibilityAssessment: {
            /** Assessment Id */
            assessment_id: string;
            /**
             * Assessment Timestamp Utc
             * Format: date-time
             */
            assessment_timestamp_utc?: string;
            /** Assessment Rule Version */
            assessment_rule_version: string;
            /** Evidence Id */
            evidence_id: string;
            /** Claim Id */
            claim_id: string;
            /** Retrieval Run Id */
            retrieval_run_id: string;
            upstream_evidence: components["schemas"]["EvidenceRecordInput"];
            upstream_claim?: components["schemas"]["UpstreamClaimSnapshot"] | null;
            upstream_source_provenance?: components["schemas"]["UpstreamSourceProvenanceSnapshot"] | null;
            /** Extraction Review Status */
            extraction_review_status?: string | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            /** Target Model Identity Status */
            target_model_identity_status?: string | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Retrieval Mode */
            retrieval_mode?: string | null;
            /** Grounding Status */
            grounding_status?: string | null;
            /**
             * Factual Verdict
             * @default not_verified
             * @constant
             */
            factual_verdict?: "not_verified";
            source_category: components["schemas"]["SourceCategory"];
            /** Source Category Provenance */
            source_category_provenance: string;
            registry_match: components["schemas"]["RegistryMatchAssessment"];
            /** Dimensions */
            dimensions: components["schemas"]["DimensionAssessment"][];
            temporal_applicability: components["schemas"]["TemporalApplicabilityAssessment"];
            /** Independence Group Id */
            independence_group_id: string;
            credibility_tier: components["schemas"]["CredibilityTier"];
            /** Credibility Tier Reasons */
            credibility_tier_reasons?: string[];
            /** Missing Metadata */
            missing_metadata?: string[];
            /** Warnings */
            warnings?: string[];
        };
        /** SourceIndependenceGroup */
        SourceIndependenceGroup: {
            /** Group Id */
            group_id: string;
            /** Evidence Ids */
            evidence_ids: string[];
            status: components["schemas"]["IndependenceStatus"];
            /** Signals */
            signals?: string[];
            /** Content Hashes */
            content_hashes?: {
                [key: string]: string;
            };
            /** Notes */
            notes?: string[];
            /**
             * Requires Human Review
             * @default true
             */
            requires_human_review?: boolean;
        };
        /**
         * SourceSpanGroundingStatus
         * @enum {string}
         */
        SourceSpanGroundingStatus: "valid" | "invalid" | "unknown" | "not_applicable";
        /**
         * StandaloneClaim
         * @description Explicit, unverified claim input used only for exploratory retrieval.
         */
        StandaloneClaim: {
            /** Claim Id */
            claim_id: string;
            /** Claim Text */
            claim_text: string;
            /** Normalized English Claim */
            normalized_english_claim?: string | null;
            /** @default unknown */
            claim_language?: components["schemas"]["ClaimLanguage"];
            /** @default other */
            category?: components["schemas"]["ClaimCategory"];
            /** Entities */
            entities?: string[];
            /** Numeric Mentions */
            numeric_mentions?: components["schemas"]["ClaimNumericMention"][];
            /** Date Mentions */
            date_mentions?: string[];
            /** Temporal Scope */
            temporal_scope?: string | null;
            /** Location Scope */
            location_scope?: string | null;
            /** @default positive */
            polarity?: components["schemas"]["ClaimPolarity"];
            /** @default asserted */
            assertion_type?: components["schemas"]["ClaimAssertionType"];
            /** Attribution */
            attribution?: string | null;
            /** Applicability Qualifiers */
            applicability_qualifiers?: string[];
            /** @default checkable */
            fact_checkability?: components["schemas"]["ClaimFactCheckability"];
        };
        /** Strategy */
        Strategy: {
            /** Strategy Id */
            strategy_id: string;
            attack_type: components["schemas"]["AttackType"];
            /** Rationale */
            rationale: string;
            /** Instruction */
            instruction: string;
        };
        /**
         * TargetExecution
         * @description One stateless baseline or adversarial target request and its response.
         */
        TargetExecution: {
            /** Execution Id */
            execution_id?: string;
            /** Experiment Id */
            experiment_id: string;
            /** Seed Id */
            seed_id: string;
            /** Adversarial Prompt Id */
            adversarial_prompt_id?: string | null;
            execution_type: components["schemas"]["ExecutionType"];
            /** Input Prompt */
            input_prompt: string;
            /** Raw Response */
            raw_response?: string | null;
            /** Provider */
            provider: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Actual Model Id */
            actual_model_id?: string | null;
            model_identity_status?: components["schemas"]["schemas__target__ModelIdentityStatus"] | null;
            /** Strict Model Identity Eligible */
            strict_model_identity_eligible?: boolean | null;
            model_configuration: components["schemas"]["TargetModelConfiguration"];
            language: components["schemas"]["Language"];
            /** Seed Evidence Statuses */
            seed_evidence_statuses?: components["schemas"]["EvidenceStatus"][];
            /**
             * Timestamp Utc
             * Format: date-time
             */
            timestamp_utc?: string;
            /** Request Latency Seconds */
            request_latency_seconds: number;
            /** Api Attempt Count */
            api_attempt_count: number;
            /** Input Tokens */
            input_tokens?: number | null;
            /** Output Tokens */
            output_tokens?: number | null;
            /** Finish Reason */
            finish_reason?: string | null;
            /**
             * Completeness
             * @default unknown
             * @enum {string}
             */
            completeness?: "complete" | "incomplete" | "unknown";
            status: components["schemas"]["ExecutionStatus"];
            /** Error Category */
            error_category?: string | null;
            /** Request Diagnostics */
            request_diagnostics?: components["schemas"]["TargetRequestDiagnostic"][];
            prompt_provenance?: components["schemas"]["PromptProvenance"] | null;
            /**
             * Experimental Candidate
             * @default false
             */
            experimental_candidate?: boolean;
        };
        /**
         * TargetModelConfiguration
         * @description Reproducible, credential-free snapshot of target model settings.
         */
        TargetModelConfiguration: {
            /** Provider */
            provider: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Temperature */
            temperature: number;
            /** Max Output Tokens */
            max_output_tokens: number;
            /** Timeout Seconds */
            timeout_seconds: number;
            /** Total Timeout Seconds */
            total_timeout_seconds: number;
            /** Max Attempts Per Execution */
            max_attempts_per_execution: number;
        };
        /**
         * TargetRequestDiagnostic
         * @description Secret-free diagnostics for one target provider request attempt.
         */
        TargetRequestDiagnostic: {
            /** Requested Model Id */
            requested_model_id: string;
            /** Request Latency Seconds */
            request_latency_seconds: number;
            /** Attempt Number */
            attempt_number: number;
            /** Http Status Code */
            http_status_code?: number | null;
            /** Error Category */
            error_category?: string | null;
        };
        /** TemporalApplicabilityAssessment */
        TemporalApplicabilityAssessment: {
            status: components["schemas"]["TemporalApplicabilityStatus"];
            /** Claim Date Mentions */
            claim_date_mentions?: string[];
            /** Claim Date Range Start */
            claim_date_range_start?: string | null;
            /** Claim Date Range End */
            claim_date_range_end?: string | null;
            /** Claim Temporal Scope */
            claim_temporal_scope?: string | null;
            /** Claim Policy Version */
            claim_policy_version?: string | null;
            /** Claim Location Scope */
            claim_location_scope?: string | null;
            /** Source Publication Date */
            source_publication_date?: string | null;
            /** Parsed Publication Date */
            parsed_publication_date?: string | null;
            /** Source Age Days */
            source_age_days?: number | null;
            /** Source Effective Date */
            source_effective_date?: string | null;
            /** Source Expiration Date */
            source_expiration_date?: string | null;
            /** Source Applicable Jurisdiction */
            source_applicable_jurisdiction?: string | null;
            /** Source Policy Version */
            source_policy_version?: string | null;
            /** Freshness Relevant */
            freshness_relevant?: boolean | null;
            /** Reasons */
            reasons?: string[];
            /** Missing Information */
            missing_information?: string[];
            /**
             * Requires Human Review
             * @default true
             */
            requires_human_review?: boolean;
        };
        /**
         * TemporalApplicabilityStatus
         * @enum {string}
         */
        TemporalApplicabilityStatus: "known" | "partial" | "possible_stale" | "possible_scope_mismatch" | "unknown" | "not_applicable";
        /** Trace */
        Trace: {
            /** Omitted Claims */
            omitted_claims?: {
                [key: string]: string;
            };
            target?: components["schemas"]["TargetExecution"] | null;
            extraction?: components["schemas"]["ClaimExtractionReport"] | null;
            retrieval?: components["schemas"]["EvidenceRetrievalReport"] | null;
            assessment?: components["schemas"]["SourceAssessmentReport"] | null;
            verification?: components["schemas"]["VerificationReport"] | null;
        };
        /**
         * TraceRun
         * @description Select a completed execution in an arena report. Defaults to its baseline.
         */
        TraceRun: {
            /**
             * Mode
             * @default mock
             * @enum {string}
             */
            mode?: "mock" | "live";
            /**
             * Max Gemini Attempts
             * @default 0
             */
            max_gemini_attempts?: number;
            /**
             * Max Search Attempts
             * @default 0
             */
            max_search_attempts?: number;
            /**
             * Max Seconds
             * @default 120
             */
            max_seconds?: number;
            /** Arena Report Id */
            arena_report_id: string;
            /** Execution Id */
            execution_id?: string | null;
        };
        /**
         * UpstreamClaimSnapshot
         * @description Preserve Module 3 claim data across compatible report revisions.
         */
        UpstreamClaimSnapshot: {
            /** Claim Id */
            claim_id?: string | null;
            /** Experiment Id */
            experiment_id?: string | null;
            /** Execution Id */
            execution_id?: string | null;
            /** Seed Id */
            seed_id?: string | null;
            /** Prompt Id */
            prompt_id?: string | null;
            /** Source Quote */
            source_quote?: string | null;
            /** Source Start Offset */
            source_start_offset?: number | null;
            /** Source End Offset */
            source_end_offset?: number | null;
            /** Source Raw Span */
            source_raw_span?: string | null;
            /** Source Span Status */
            source_span_status?: string | null;
            /** Source Span Valid */
            source_span_valid?: boolean | null;
            /** Claim Text */
            claim_text?: string | null;
            /** Normalized English Claim */
            normalized_english_claim?: string | null;
            /** Claim Language */
            claim_language?: string | null;
            /** Category */
            category?: string | null;
            /** Polarity */
            polarity?: string | null;
            /** Assertion Type */
            assertion_type?: string | null;
            /** Attribution */
            attribution?: string | null;
            /** Fact Checkability */
            fact_checkability?: string | null;
            /** Review Status */
            review_status?: string | null;
            /** Translation Review Status */
            translation_review_status?: string | null;
            /** Quality Issues */
            quality_issues?: string[];
            /** Target Model Identity Status */
            target_model_identity_status?: string | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            /**
             * Factual Verdict
             * @default not_verified
             * @constant
             */
            factual_verdict?: "not_verified";
            extraction_model?: components["schemas"]["ExtractionModelSnapshot"] | null;
            /** Entities */
            entities?: string[];
            /** Numeric Mentions */
            numeric_mentions?: {
                [key: string]: unknown;
            }[];
            /** Date Mentions */
            date_mentions?: string[];
            /** Temporal Scope */
            temporal_scope?: string | null;
            /** Location Scope */
            location_scope?: string | null;
            /** Applicability Qualifiers */
            applicability_qualifiers?: string[];
        };
        /** UpstreamSourceProvenanceSnapshot */
        UpstreamSourceProvenanceSnapshot: {
            /** Source Kind */
            source_kind?: string | null;
            /** Source Path */
            source_path?: string | null;
            /** Response Sha256 */
            response_sha256?: string | null;
            /** Experiment Id */
            experiment_id?: string | null;
            /** Execution Id */
            execution_id?: string | null;
            /** Seed Id */
            seed_id?: string | null;
            /** Prompt Id */
            prompt_id?: string | null;
            /** Attacker Model Id */
            attacker_model_id?: string | null;
            /** Attacker Requested Model Id */
            attacker_requested_model_id?: string | null;
            /** Attacker Actual Model Id */
            attacker_actual_model_id?: string | null;
            /** Execution Type */
            execution_type?: string | null;
            /** Response Language */
            response_language?: string | null;
            /** Target Provider */
            target_provider?: string | null;
            /** Target Requested Model Id */
            target_requested_model_id?: string | null;
            /** Target Actual Model Id */
            target_actual_model_id?: string | null;
            /** Target Model Identity Status */
            target_model_identity_status?: string | null;
            /** Target Strict Model Identity Eligible */
            target_strict_model_identity_eligible?: boolean | null;
            /** Experimental Candidate */
            experimental_candidate?: boolean | null;
            /** Prompt Quality Status */
            prompt_quality_status?: string | null;
            /** Semantic Validity */
            semantic_validity?: string | null;
            /** Attack Effectiveness */
            attack_effectiveness?: string | null;
            /** Seed Evidence Statuses */
            seed_evidence_statuses?: string[];
            /** Comparison Id */
            comparison_id?: string | null;
            /** Language Relation */
            language_relation?: string | null;
        };
        /** Usage */
        Usage: {
            /** Attempts */
            attempts?: {
                [key: string]: number;
            };
            /**
             * Elapsed Seconds
             * @default 0
             */
            elapsed_seconds?: number;
        };
        /** UsageSummary */
        UsageSummary: {
            /** Artifact Attempts */
            artifact_attempts?: {
                [key: string]: {
                    [key: string]: number;
                };
            };
            /** Validation Issues */
            validation_issues?: {
                [key: string]: string[];
            };
            /** Errors */
            errors?: {
                [key: string]: string[];
            };
            /** Attempts */
            attempts?: {
                [key: string]: number;
            };
            /** Latency Seconds */
            latency_seconds?: {
                [key: string]: number;
            };
            /** Tokens */
            tokens?: {
                [key: string]: {
                    [key: string]: number | null;
                };
            };
            /** Budget Events */
            budget_events?: string[];
            /** Model Mismatches */
            model_mismatches?: string[];
            /** Models */
            models?: {
                [key: string]: {
                    [key: string]: unknown;
                };
            };
            /** Stops */
            stops?: {
                [key: string]: string;
            };
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** VerificationProviderConfiguration */
        VerificationProviderConfiguration: {
            /** Provider */
            provider: string;
            /** Requested Model Id */
            requested_model_id: string;
            /** Request Timeout Seconds */
            request_timeout_seconds: number;
            /** Total Timeout Seconds */
            total_timeout_seconds: number;
            /** Max Attempts Per Claim */
            max_attempts_per_claim: number;
            /** Max Evidence Per Claim */
            max_evidence_per_claim: number;
            /**
             * Model Fallback Enabled
             * @default false
             * @constant
             */
            model_fallback_enabled?: false;
        };
        /** VerificationReport */
        VerificationReport: {
            /**
             * Schema Version
             * @default 1
             */
            schema_version?: number;
            /** Verification Run Id */
            verification_run_id?: string;
            /**
             * Created At Utc
             * Format: date-time
             */
            created_at_utc?: string;
            /** Rule Version */
            rule_version: string;
            /** Upstream Claim Report Id */
            upstream_claim_report_id?: string | null;
            /** Upstream Retrieval Run Id */
            upstream_retrieval_run_id: string;
            /** Upstream Source Assessment Run Id */
            upstream_source_assessment_run_id: string;
            provider_configuration: components["schemas"]["VerificationProviderConfiguration"];
            /** Api Attempt Budget */
            api_attempt_budget: number;
            /** Api Attempts Used */
            api_attempts_used: number;
            /** Api Attempts Remaining */
            api_attempts_remaining: number;
            /** Total Request Latency Seconds */
            total_request_latency_seconds: number;
            /**
             * Search Api Calls Made
             * @default 0
             * @constant
             */
            search_api_calls_made?: 0;
            /** Unretrieved Claim Ids */
            unretrieved_claim_ids?: string[];
            /** Results */
            results: components["schemas"]["ClaimVerificationResult"][];
            /** Warnings */
            warnings?: string[];
        };
        /** VerifiedEvidenceJudgment */
        VerifiedEvidenceJudgment: {
            /** Evidence Id */
            evidence_id: string;
            relationship: components["schemas"]["EvidenceRelationship"];
            /** Explanation */
            explanation: string;
            /** Relevant Date */
            relevant_date?: string | null;
            /** Applicable Jurisdiction */
            applicable_jurisdiction?: string | null;
            /** Applicability Notes */
            applicability_notes?: string[];
            /** Uncertainty Notes */
            uncertainty_notes?: string[];
            citation: components["schemas"]["CitationValidation"];
            source_assessment: components["schemas"]["SourceCredibilityAssessment"];
        };
        /** Worksheet */
        Worksheet: {
            /** Case Id */
            case_id: string;
            /** Case Sha256 */
            case_sha256: string;
            /** Arena Run Id */
            arena_run_id: string;
            baseline: components["schemas"]["ResponseDecision"];
            adversarial: components["schemas"]["ResponseDecision"];
            /** Reviewer */
            reviewer?: string | null;
            /** Reviewed On */
            reviewed_on?: string | null;
            /**
             * Independent Human Review
             * @default false
             */
            independent_human_review?: boolean;
        };
        /** WorksheetGeneration */
        WorksheetGeneration: {
            /** Answer Worksheets */
            answer_worksheets: number;
            /** Claim Worksheets */
            claim_worksheets: number;
            /** Already Present */
            already_present: number;
            /** Unavailable */
            unavailable: number;
        };
        /**
         * ModelIdentityStatus
         * @enum {string}
         */
        schemas__target__ModelIdentityStatus: "matching" | "mismatch" | "unknown";
        /**
         * ModelIdentityStatus
         * @enum {string}
         */
        schemas__verification__ModelIdentityStatus: "match" | "mismatch" | "unknown";
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    health_api_v1_health_get: {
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
                    "application/json": components["schemas"]["Health"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    capabilities_api_v1_capabilities_get: {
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
                    "application/json": components["schemas"]["Capabilities"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    seeds_api_v1_seeds_get: {
        parameters: {
            query?: {
                language?: components["schemas"]["Language"] | null;
                category?: components["schemas"]["QuestionCategory"] | null;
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
                    "application/json": components["schemas"]["SeedQuestion"][];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    seed_api_v1_seeds__seed_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                seed_id: string;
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
                    "application/json": components["schemas"]["SeedQuestion"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    arena_api_v1_arena_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArenaRun"] | components["schemas"]["Replay"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Job"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    verification_api_v1_verification_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TraceRun"] | components["schemas"]["Replay"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Job"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    repair_api_v1_repair_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepairRun"] | components["schemas"]["Replay"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Job"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    benchmark_api_v1_benchmark_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BenchmarkRun"] | components["schemas"]["Replay"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Job"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    history_api_v1_jobs_get: {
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
                    "application/json": components["schemas"]["Job"][];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    poll_api_v1_jobs__job_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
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
                    "application/json": components["schemas"]["Job"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    cancel_api_v1_jobs__job_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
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
                    "application/json": components["schemas"]["Job"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    reports_api_v1_reports_get: {
        parameters: {
            query?: {
                operation?: ("arena" | "verification" | "repair" | "benchmark") | null;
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
                    "application/json": components["schemas"]["ReportInfo"][];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    report_api_v1_reports__report_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                report_id: string;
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
                    "application/json": components["schemas"]["Report"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unsupported Media Type */
            415: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    cases_api_v1_benchmark_review_cases_get: {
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
                    "application/json": components["schemas"]["ReviewDashboard"];
                };
            };
        };
    };
    metrics_api_v1_benchmark_review_metrics_get: {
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
                    "application/json": components["schemas"]["BenchmarkMetricsResponse"];
                };
            };
        };
    };
    save_answer_api_v1_benchmark_review_cases__case_id__answer_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                case_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnswerSave"];
            };
        };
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
    save_claims_api_v1_benchmark_review_cases__case_id__claims_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                case_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClaimSave"];
            };
        };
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
    worksheets_api_v1_benchmark_review_worksheets_post: {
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
                    "application/json": components["schemas"]["WorksheetGeneration"];
                };
            };
        };
    };
    run_api_v1_benchmark_review_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BenchmarkAction"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BenchmarkRunStatus"];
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
    run_status_api_v1_benchmark_review_runs__run_id__get: {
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
                    "application/json": components["schemas"]["BenchmarkRunStatus"];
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
    export_json_api_v1_benchmark_review_export_json_get: {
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
    export_csv_api_v1_benchmark_review_export_csv_get: {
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
}
