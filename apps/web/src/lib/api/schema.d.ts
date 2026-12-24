export interface paths {
    "/v1/activity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_activity_v1_activity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/activity/{item_id}/undo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["undo_activity_v1_activity__item_id__undo_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ai/assist": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["assist_page_v1_ai_assist_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ai/classify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["classify_items_v1_ai_classify_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/approvals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_approvals_v1_approvals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/approvals/{approval_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_approval_v1_approvals__approval_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/approvals/{approval_id}/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["confirm_request_v1_approvals__approval_id__confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/approvals/{approval_id}/decision": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["decide_approval_v1_approvals__approval_id__decision_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/billing/checkout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["checkout_v1_billing_checkout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/billing/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_plan_v1_billing_plan_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/business": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_business_v1_business_get"];
        put?: never;
        post: operations["create_business_v1_business_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["patch_business_v1_business_patch"];
        trace?: never;
    };
    "/v1/business/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_members_v1_business_members_get"];
        put?: never;
        post: operations["invite_member_v1_business_members_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/business/members/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["accept_invite_v1_business_members_accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/business/members/invitation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["read_invitation_v1_business_members_invitation_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/business/members/{member_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["delete_member_v1_business_members__member_id__delete"];
        options?: never;
        head?: never;
        patch: operations["patch_member_v1_business_members__member_id__patch"];
        trace?: never;
    };
    "/v1/business/resana-org": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["link_resana_org_v1_business_resana_org_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidate-questions/{question_id}/answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["answer_candidate_question_v1_candidate_questions__question_id__answer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidates/{candidate_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_candidate_v1_candidates__candidate_id__get"];
        put?: never;
        post?: never;
        delete: operations["delete_candidate_v1_candidates__candidate_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidates/{candidate_id}/decisions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["decide_v1_candidates__candidate_id__decisions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidates/{candidate_id}/files/{file_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_file_v1_candidates__candidate_id__files__file_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidates/{candidate_id}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["send_message_v1_candidates__candidate_id__messages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidates/{candidate_id}/notes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["add_note_v1_candidates__candidate_id__notes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/candidates/{candidate_id}/transcript": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_transcript_v1_candidates__candidate_id__transcript_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/channels": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_channels_v1_channels_get"];
        put?: never;
        post: operations["connect_channel_v1_channels_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/channels/bots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["channel_bots_v1_channels_bots_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/channels/{channel_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["disconnect_channel_v1_channels__channel_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/chat/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["owner_message_v1_chat_messages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/chat/ticket": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["owner_ticket_v1_chat_ticket_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/decisions/{decision_id}/undo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["undo_decision_v1_decisions__decision_id__undo_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/exports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["create_export_v1_exports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/exports/{export_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_export_v1_exports__export_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_hires_v1_hires_get"];
        put?: never;
        post: operations["create_hire_v1_hires_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_hire_v1_hires__hire_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["patch_hire_v1_hires__hire_id__patch"];
        trace?: never;
    };
    "/v1/hires/{hire_id}/ad": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_ad_v1_hires__hire_id__ad_get"];
        put: operations["put_ad_v1_hires__hire_id__ad_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/ad/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["approve_ad_v1_hires__hire_id__ad_approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/ad/regenerate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["regenerate_ad_v1_hires__hire_id__ad_regenerate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/ad/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ad_versions_v1_hires__hire_id__ad_versions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/budgets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["submit_budget_v1_hires__hire_id__budgets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["cancel_hire_v1_hires__hire_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/candidate-questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["candidate_questions_v1_hires__hire_id__candidate_questions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/candidates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_candidates_v1_hires__hire_id__candidates_get"];
        put?: never;
        post: operations["add_candidate_v1_hires__hire_id__candidates_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/companion": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hire_companion_v1_hires__hire_id__companion_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/duplicate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["duplicate_hire_v1_hires__hire_id__duplicate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/export-to-kadr": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["preview_kadr_v1_hires__hire_id__export_to_kadr_get"];
        put?: never;
        post: operations["export_to_kadr_v1_hires__hire_id__export_to_kadr_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/extend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["extend_hire_v1_hires__hire_id__extend_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/forwards": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["forward_v1_hires__hire_id__forwards_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/intake": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["answer_intake_v1_hires__hire_id__intake_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/interview-slots/propose": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["propose_v1_hires__hire_id__interview_slots_propose_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/kadr-status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["kadr_status_v1_hires__hire_id__kadr_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/links": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_links_v1_hires__hire_id__links_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/pause": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["pause_hire_v1_hires__hire_id__pause_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/poster": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["poster_v1_hires__hire_id__poster_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/publications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_publications_v1_hires__hire_id__publications_get"];
        put?: never;
        post: operations["add_publication_v1_hires__hire_id__publications_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/rejections/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["rejections_confirm_v1_hires__hire_id__rejections_confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/rejections/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["rejections_preview_v1_hires__hire_id__rejections_preview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["resume_hire_v1_hires__hire_id__resume_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/salary-suggestion": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["salary_suggestion_v1_hires__hire_id__salary_suggestion_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/screening-questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_questions_v1_hires__hire_id__screening_questions_get"];
        put: operations["put_questions_v1_hires__hire_id__screening_questions_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/shortlist": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_shortlist_v1_hires__hire_id__shortlist_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/shortlist/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["refresh_shortlist_v1_hires__hire_id__shortlist_refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/stop-collecting": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["stop_collecting_v1_hires__hire_id__stop_collecting_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/hires/{hire_id}/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hire_summary_v1_hires__hire_id__summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/insights": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_insights_v1_insights_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/interviews": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_interviews_v1_interviews_get"];
        put?: never;
        post: operations["create_interview_v1_interviews_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/interviews/{interview_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["patch_interview_v1_interviews__interview_id__patch"];
        trace?: never;
    };
    "/v1/interviews/{interview_id}/ics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["interview_ics_v1_interviews__interview_id__ics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/interviews/{interview_id}/outcome": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["interview_outcome_v1_interviews__interview_id__outcome_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_me_v1_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/me/link-tokens": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["create_link_token_v1_me_link_tokens_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/memory": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_memory_v1_memory_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/memory/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["delete_memory_v1_memory__item_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/abuse-reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["abuse_reports_v1_ops_abuse_reports_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/businesses/{business_id}/reinstate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["reinstate_v1_ops_businesses__business_id__reinstate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/businesses/{business_id}/suspend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["suspend_v1_ops_businesses__business_id__suspend_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/fairness/checks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["fairness_checks_list_v1_ops_fairness_checks_get"];
        put?: never;
        post: operations["fairness_check_run_v1_ops_fairness_checks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/fairness/samples": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["fairness_v1_ops_fairness_samples_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/fairness/survey": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["fairness_survey_v1_ops_fairness_survey_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/ops/hires/{hire_id}/trace": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["trace_v1_ops_hires__hire_id__trace_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/pool": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_pool_v1_pool_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/pool/{entry_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_pool_entry_v1_pool__entry_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/apply/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["apply_v1_public_apply__code__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["candidate_status_v1_public_candidates__token__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/chat-ticket": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_chat_ticket_v1_public_candidates__token__chat_ticket_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/data-request": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_data_request_v1_public_candidates__token__data_request_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/data-request/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_data_verify_v1_public_candidates__token__data_request_verify_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/human-review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_review_v1_public_candidates__token__human_review_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/interview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["candidate_interview_v1_public_candidates__token__interview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/interview/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_cancel_v1_public_candidates__token__interview_cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/interview/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_confirm_v1_public_candidates__token__interview_confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/interview/ics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["candidate_ics_v1_public_candidates__token__interview_ics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/interview/pick": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_pick_v1_public_candidates__token__interview_pick_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/interview/reschedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_reschedule_v1_public_candidates__token__interview_reschedule_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_message_v1_public_candidates__token__messages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/pool": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_pool_v1_public_candidates__token__pool_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/unsubscribe": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_unsubscribe_v1_public_candidates__token__unsubscribe_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/uploads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_upload_v1_public_candidates__token__uploads_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/candidates/{token}/withdraw": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["candidate_withdraw_v1_public_candidates__token__withdraw_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/captcha": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_captcha_v1_public_captcha_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/jobs/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_job_v1_public_jobs__code__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/payments/zarinpal": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["zarinpal_return_v1_public_payments_zarinpal_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/reports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["report_v1_public_reports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/public/t/{code}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["track_v1_public_t__code__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/publications/{publication_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_publication_v1_publications__publication_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/publications/{publication_id}/mark-posted": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["mark_posted_v1_publications__publication_id__mark_posted_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/publications/{publication_id}/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_publication_v1_publications__publication_id__sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/settings/autonomy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_autonomy_v1_settings_autonomy_get"];
        put: operations["put_autonomy_v1_settings_autonomy_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/settings/availability": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_availability_v1_settings_availability_get"];
        put: operations["put_availability_v1_settings_availability_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/settings/calendar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_calendar_v1_settings_calendar_get"];
        put: operations["put_calendar_v1_settings_calendar_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/settings/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_notifications_v1_settings_notifications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["patch_notifications_v1_settings_notifications_patch"];
        trace?: never;
    };
    "/v1/settings/templates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_templates_v1_settings_templates_get"];
        put: operations["put_templates_v1_settings_templates_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/shortlist-items/{item_id}/choice": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["choose_v1_shortlist_items__item_id__choice_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/webhooks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_webhooks_v1_webhooks_get"];
        put?: never;
        post: operations["create_webhook_v1_webhooks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/webhooks/{webhook_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["delete_webhook_v1_webhooks__webhook_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/webhooks/{webhook_id}/deliveries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["webhook_deliveries_v1_webhooks__webhook_id__deliveries_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/webhooks/{webhook_id}/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["test_webhook_v1_webhooks__webhook_id__test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/workforce": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["workforce_report_v1_workforce_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/workforce/{plan_id}/decision": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["decide_budget_v1_workforce__plan_id__decision_post"];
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
        AbuseReportOut: {
            created_at: string;
            details: string | null;
            hire_id: string | null;
            id: string;
            reason: string;
            source: string;
            status: string;
        };
        ActivityOut: {
            actor: string;
            actor_name: string | null;
            approval_ref: string | null;
            at: string;
            hire_id: string | null;
            id: string;
            kind: string;
            summary: string;
            undoable: boolean;
        };
        AdChecks: {
            abuse_reasons: string[];
            abuse_risk: string;
            bias_flags: components["schemas"]["BiasFlagOut"][];
        };
        AdOut: {
            approved_at: string | null;
            approved_by: string | null;
            change_note: string | null;
            checks: components["schemas"]["AdChecks"];
            created_at: string;
            fact_sheet: {
                [key: string]: unknown;
            };
            hire_id: string;
            id: string;
            options: {
                [key: string]: unknown;
            };
            pending_action_id?: string | null;
            public_url?: string | null;
            screening_questions: components["schemas"]["ScreeningQuestionIO"][];
            status: string;
            variants: {
                [key: string]: components["schemas"]["Variant"];
            };
            version: number;
        };
        AdPut: {
            change_note?: string | null;
            fact_sheet?: {
                [key: string]: unknown;
            } | null;
            variants?: {
                [key: string]: components["schemas"]["Variant"];
            } | null;
        };
        AdRegenerate: {
            instruction: string;
        };
        AdVersionOut: {
            approved_at: string | null;
            change_note: string | null;
            created_at: string;
            id: string;
            status: string;
            version: number;
        };
        AnswerOut: {
            at: string | null;
            display: string | null;
            from_voice: boolean;
            question: string;
            question_id: string;
            text: string;
        };
        ApplyIn: {
            captcha: components["schemas"]["CaptchaIn"];
            name: string;
            phone?: string | null;
        };
        ApplyOut: {
            candidate_token: string;
            conversation: string;
            resumed: boolean;
            status_url: string;
        };
        ApprovalDecisionIn: {
            decision: "approve" | "reject";
            payload?: {
                [key: string]: unknown;
            } | null;
        };
        ApprovalDecisionOut: {
            executed: boolean;
            id: string;
            status: string;
        };
        ApprovalOut: {
            action: string;
            approval_request_id: string | null;
            can_decide: boolean;
            created_at: string;
            hire_id: string | null;
            id: string;
            payload: {
                [key: string]: unknown;
            };
            required_power: string | null;
            role_title: string | null;
            status: string;
            summary: string;
            version: number;
        };
        AssessmentOut: {
            band: string;
            concerns: string[];
            created_at: string;
            criteria: components["schemas"]["CriterionOut"][];
            match_score: number;
            model_version: string;
            prompt_version: string;
            reasons: {
                [key: string]: unknown;
            }[];
        };
        AssistActionOut: {
            label: string;
            prompt: string;
        };
        AssistIn: {
            context: {
                [key: string]: unknown;
            };
            instruction?: string | null;
            labels?: components["schemas"]["AssistLabelIn"][] | null;
            locale: "en" | "fa";
            product?: string | null;
            refresh: boolean;
            surface: string;
            task: "summarize" | "classify" | "suggest" | "explain" | "draft";
            title?: string | null;
        };
        AssistLabelIn: {
            description: string;
            value: string;
        };
        AssistLabelOut: {
            confidence: number;
            rationale: string;
            value: string;
        };
        AssistOut: {
            actions: components["schemas"]["AssistActionOut"][];
            cached: boolean;
            draft: string | null;
            generated_at: string;
            headline: string;
            label: components["schemas"]["AssistLabelOut"] | null;
            model: string | null;
            points: components["schemas"]["AssistPointOut"][];
            source: "model" | "rules";
            task: "summarize" | "classify" | "suggest" | "explain" | "draft";
        };
        AssistPointOut: {
            text: string;
            tone: "neutral" | "good" | "warn" | "risk";
        };
        AutonomyIO: {
            auto_actions?: ("message_ack" | "message_reviewing" | "invite")[];
            daily_caps?: {
                [key: string]: number;
            };
            profile: "observe" | "suggest" | "act_with_approval" | "autonomous_within_limits";
            quiet_hours?: {
                [key: string]: string;
            };
        };
        AvailabilityIn: {
            confirm: boolean;
            exceptions?: string[] | null;
            expected_version?: number | null;
            gap_minutes?: number | null;
            session_minutes?: number | null;
            text?: string | null;
            weekly_slots?: components["schemas"]["WeeklySlotIO"][] | null;
        };
        AvailabilityOut: {
            confirmed: boolean;
            exceptions: string[];
            gap_minutes: number;
            session_minutes: number;
            summary: string;
            timezone: string;
            version: number;
            weekly_slots: components["schemas"]["WeeklySlotIO"][];
        };
        BiasFlagOut: {
            alternative: string;
            attribute: string;
            span: string;
        };
        Body_candidate_upload_v1_public_candidates__token__uploads_post: {
            file: string;
        };
        Body_forward_v1_hires__hire_id__forwards_post: {
            file?: string | null;
            name: string;
            note?: string | null;
            phone?: string | null;
        };
        BotsOut: {
            bale: string;
            telegram: string;
        };
        BusinessCreate: {
            address?: string | null;
            area?: string | null;
            city: string;
            industry: "cafe_restaurant" | "retail" | "office" | "workshop" | "clinic" | "startup" | "other";
            name: string;
            size: "1-5" | "6-10" | "11-20" | "21-50";
            tone: "friendly" | "formal";
        };
        BusinessOut: {
            address: string | null;
            area: string | null;
            city: string;
            created_at: string;
            id: string;
            industry: string;
            name: string;
            owner_name: string;
            plan: string;
            pool_enabled: boolean;
            resana_org_id?: string | null;
            retention_months: number;
            size: string;
            status: string;
            timezone: string;
            tone: string;
            verified_phone: boolean;
            version: number;
        };
        BusinessPatch: {
            address?: string | null;
            area?: string | null;
            city?: string | null;
            industry?: ("cafe_restaurant" | "retail" | "office" | "workshop" | "clinic" | "startup" | "other") | null;
            name?: string | null;
            pool_enabled?: boolean | null;
            retention_months?: number | null;
            size?: ("1-5" | "6-10" | "11-20" | "21-50") | null;
            tone?: ("friendly" | "formal") | null;
        };
        CalendarIO: {
            connection_id?: string | null;
        };
        CandidateCreate: {
            name: string;
            phone: string;
            send_link: boolean;
        };
        CandidateCreateOut: {
            candidate: components["schemas"]["CandidateListItem"];
            pending_action_id: string | null;
        };
        CandidateDetail: {
            added_by: string;
            answers: components["schemas"]["AnswerOut"][];
            assessment: components["schemas"]["AssessmentOut"] | null;
            assessment_pending: boolean;
            band: string | null;
            channel: string;
            completed_at: string | null;
            consent_at: string | null;
            created_at: string;
            cv: {
                [key: string]: unknown;
            } | null;
            decision: {
                [key: string]: unknown;
            } | null;
            display_name: string;
            full_name: string;
            handoffs: {
                [key: string]: unknown;
            }[];
            hire_id: string;
            id: string;
            interviews: components["schemas"]["InterviewOut"][];
            notes: components["schemas"]["NoteOut"][];
            phone: string | null;
            questions: components["schemas"]["CandidateQuestionOut"][];
            score: number | null;
            session_state: string | null;
            source: string;
            status: "new" | "screening" | "screened" | "shortlisted" | "interview_scheduled" | "interviewed" | "hired" | "rejected" | "withdrawn";
            timeline: components["schemas"]["TimelineItem"][];
        };
        CandidateListItem: {
            added_by: string;
            assessment_pending: boolean;
            band: string | null;
            channel: string;
            completed: boolean;
            completed_at: string | null;
            created_at: string;
            display_name: string;
            has_cv: boolean;
            id: string;
            score: number | null;
            source: string;
            status: "new" | "screening" | "screened" | "shortlisted" | "interview_scheduled" | "interviewed" | "hired" | "rejected" | "withdrawn";
        };
        CandidateQuestionAnswer: {
            add_to_fact_sheet: boolean;
            answer: string;
        };
        CandidateQuestionOut: {
            answer: string | null;
            asked_count: number;
            candidate_id: string;
            created_at: string;
            display_name: string;
            id: string;
            status: string;
            text: string;
        };
        CaptchaIn: {
            challenge: string;
            nonce: string;
        };
        CaptchaOut: {
            challenge: string;
            difficulty: number;
        };
        ChannelCreate: {
            handle: string;
            platform: "bale" | "telegram";
            title: string;
        };
        ChannelOut: {
            bot_is_admin: boolean;
            handle: string;
            id: string;
            platform: string;
            status: string;
            title: string;
            verified_at: string | null;
        };
        ChannelStat: {
            channel: string;
            clicks: number;
            completions: number;
            mode: string;
            starts: number;
            status: string;
        };
        ChatReplyOut: {
            context?: {
                [key: string]: unknown;
            };
            messages: {
                [key: string]: unknown;
            }[];
        };
        ChatTicketOut: {
            conversation: string;
            expires_in: number;
            poll_url: string;
            ticket: string;
            ws_url: string;
        };
        CheckoutIn: {
            hire_id?: string | null;
            product: "project" | "extension" | "plus";
        };
        CheckoutOut: {
            checkout_url: string;
            session_id: string;
        };
        ChoiceIn: {
            choice: "interview" | "later" | "no";
            note?: string | null;
        };
        ChoiceOut: {
            choice: string;
            next_actions: components["schemas"]["NextAction"][];
            shortlist_item_id: string;
        };
        CompanionTaskOut: {
            attention?: {
                [key: string]: unknown;
            } | null;
            created_at?: string | null;
            error?: string | null;
            id: string;
            kind: string;
            progress?: string | null;
            provider: string;
            publication_id: string | null;
            status: string;
        };
        Confirmation: {
            confirm: true;
            review: components["schemas"]["DraftReview"];
        };
        Counts: {
            candidates: number;
            completed: number;
            interviews: number;
            pending_approvals: number;
            shortlisted: number;
        };
        CreditOut: {
            created_at: string;
            expires_at: string | null;
            hire_id: string | null;
            id: string;
            kind: string;
            status: string;
        };
        CriterionOut: {
            concern: string | null;
            criterion: string;
            evidence: string;
            question_key: string;
            reason: string | null;
            verdict: string;
            weight: number;
        };
        DataRequestIn: {
            kind: "erase" | "export";
        };
        DataRequestOut: {
            masked_phone: string;
            otp_id: string;
        };
        DataVerifyIn: {
            code: string;
            kind: "erase" | "export";
            otp_id: string;
        };
        DecisionIn: {
            note?: string | null;
            start_date?: string | null;
            type: "advance" | "reject" | "hire";
        };
        DecisionNext: {
            kind: string;
            pending_count: number;
            preview_url: string;
        };
        DecisionOut: {
            candidate_status: "new" | "screening" | "screened" | "shortlisted" | "interview_scheduled" | "interviewed" | "hired" | "rejected" | "withdrawn";
            decision_id: string;
            hire_state: "intake" | "salary" | "ad_draft" | "awaiting_publish_approval" | "published" | "collecting" | "screening" | "shortlist_ready" | "interviewing" | "deciding" | "paused" | "completed" | "cancelled";
            next?: components["schemas"]["DecisionNext"] | null;
        };
        DraftReview: {
            city: string | null;
            employment_type: "part_time" | "full_time";
            headcount: number;
            hire_id: string;
            org_id: string;
            salary_max?: number | null;
            salary_min?: number | null;
            show_salary: boolean;
            title: string;
            version: number;
        };
        ExportIn: {
            hire_id?: string | null;
            kind: "candidates_csv" | "project_pdf" | "business_archive";
        };
        ExportOut: {
            created_at: string;
            expires_at: string | null;
            id: string;
            kind: string;
            status: string;
            url: string | null;
        };
        FairnessCheckOut: {
            by_attribute: {
                [key: string]: number;
            };
            details: components["schemas"]["FairnessFlipOut"][];
            flips: number;
            id: string;
            perturbations: number;
            run_at: string;
            sampled: number;
        };
        FairnessFlipOut: {
            attribute: string;
            band_after: string;
            band_before: string;
            hire_id: string;
            placement: "before" | "after";
            question_key: string;
            score_after: number;
            score_before: number;
            statement: string;
        };
        FairnessSurveyOut: {
            average: number | null;
            distribution: {
                [key: string]: number;
            } | null;
            minimum: number;
            responses: number;
        };
        FileLinkOut: {
            expires_in: number;
            url: string;
        };
        FunnelOut: {
            completions: number;
            hired: number;
            interviews: number;
            shortlisted: number;
            starts: number;
            views: number;
        };
        HireCompanionOut: {
            available: boolean;
            status?: {
                [key: string]: unknown;
            } | null;
            tasks: components["schemas"]["CompanionTaskOut"][];
        };
        HireCreate: {
            channel_origin: "web" | "bale" | "telegram" | "mcp";
            headcount?: number | null;
            text: string;
        };
        HireOut: {
            always_on: boolean;
            area: string | null;
            channel_origin: string;
            city: string | null;
            collecting: boolean;
            counts: components["schemas"]["Counts"];
            created_at: string;
            experience_min_years: number | null;
            expires_at: string | null;
            headcount: number;
            hired_count: number;
            id: string;
            industry: string;
            intake?: components["schemas"]["IntakeOut"] | null;
            manager?: components["schemas"]["ProjectManager"] | null;
            must_have: string[];
            next_step: components["schemas"]["NextStep"];
            nice_to_have: string[];
            outcome: string | null;
            paused_from: string | null;
            published_at: string | null;
            role_title: string;
            salary: components["schemas"]["SalaryOut"];
            schedule: components["schemas"]["ScheduleOut"];
            shortlist_quorum: number;
            shortlist_size: number;
            show_salary: boolean;
            start: string | null;
            started_at: string | null;
            state: "intake" | "salary" | "ad_draft" | "awaiting_publish_approval" | "published" | "collecting" | "screening" | "shortlist_ready" | "interviewing" | "deciding" | "paused" | "completed" | "cancelled";
            version: number;
        };
        HirePage: {
            cities: string[];
            cities_truncated: boolean;
            items: components["schemas"]["HireOut"][];
            next_cursor?: string | null;
            page: number;
            pages: number;
            total: number;
        };
        HirePatch: {
            always_on?: boolean | null;
            area?: string | null;
            city?: string | null;
            experience_min_years?: number | null;
            headcount?: number | null;
            hours?: string | null;
            insurance?: boolean | null;
            manager_member_id?: string | null;
            must_have?: string[] | null;
            nice_to_have?: string[] | null;
            role_title?: string | null;
            salary_max?: number | null;
            salary_min?: number | null;
            salary_negotiable?: boolean | null;
            shortlist_quorum?: number | null;
            shortlist_size?: number | null;
            show_salary?: boolean | null;
            start?: string | null;
        };
        HireSummaryOut: {
            channels: components["schemas"]["ChannelStat"][];
            funnel: components["schemas"]["FunnelOut"];
            hire_id: string;
            time_to_hire_days: number | null;
            time_to_publish_minutes: number | null;
            time_to_shortlist_hours: number | null;
        };
        InsightBands: {
            possible: number;
            strong: number;
            weak: number;
        };
        InsightBucket: {
            applied: number;
            screened: number;
            start: string;
        };
        InsightFunnel: {
            applied: number;
            hired: number;
            interviewed: number;
            screened: number;
            shortlisted: number;
        };
        InsightHires: {
            active: number;
            cancelled: number;
            drafts: number;
            filled: number;
            unfilled: number;
        };
        InsightInterviews: {
            held: number;
            no_show: number;
            show_rate: number | null;
        };
        InsightSource: {
            applied: number;
            hired: number;
            screened: number;
            source: string;
            strong: number;
        };
        InsightsOut: {
            bands: components["schemas"]["InsightBands"];
            bucket_days: number;
            days: number;
            funnel: components["schemas"]["InsightFunnel"];
            hires: components["schemas"]["InsightHires"];
            interviews: components["schemas"]["InsightInterviews"];
            median_days_to_hire: number | null;
            median_hours_to_shortlist: number | null;
            series: components["schemas"]["InsightBucket"][];
            since: string;
            sources: components["schemas"]["InsightSource"][];
        };
        IntakeAnswer: {
            answer: string;
        };
        IntakeLine: {
            author: "owner" | "niroo";
            text: string;
            tone: "" | "warning";
        };
        IntakeOut: {
            hire_id: string;
            next_question: components["schemas"]["QuestionOut"] | null;
            pending_action_id?: string | null;
            questions_left: number;
            refused?: components["schemas"]["RefusalOut"][];
            reply: string;
            salary_suggestion?: components["schemas"]["SalarySuggestionOut"] | null;
            state: "intake" | "salary" | "ad_draft" | "awaiting_publish_approval" | "published" | "collecting" | "screening" | "shortlist_ready" | "interviewing" | "deciding" | "paused" | "completed" | "cancelled";
            summary?: components["schemas"]["SummaryRow"][];
            transcript?: components["schemas"]["IntakeLine"][];
            understood: {
                [key: string]: unknown;
            };
        };
        InterviewCreate: {
            candidate_id: string;
            kind: "in_person" | "phone" | "video";
            meeting_url?: string | null;
            place?: string | null;
            starts_at: string;
        };
        InterviewOut: {
            candidate_id: string;
            display_name: string;
            ends_at: string | null;
            hire_id: string;
            id: string;
            kind: string;
            label: string | null;
            meeting_url: string | null;
            place: string | null;
            proposed_slots: {
                [key: string]: string;
            }[];
            reschedule_count: number;
            starts_at: string | null;
            status: string;
            version: number;
        };
        InterviewPatch: {
            kind?: ("in_person" | "phone" | "video") | null;
            meeting_url?: string | null;
            place?: string | null;
            starts_at?: string | null;
            status?: "cancelled" | null;
        };
        InvitationOut: {
            already_member: boolean;
            business_id: string;
            business_name: string;
            city: string;
            display_name: string;
            expires_at: string | null;
            owner_name: string;
            powers: string[];
            role: string;
        };
        InviteAccept: {
            token: string;
        };
        KadrStatus: {
            applications: number;
            available: boolean;
            connected: boolean;
            headcount: number;
            hired: number;
            interviewing: number;
            job_id?: string | null;
            offers: number;
            status?: string | null;
            updated_at?: string | null;
        };
        LinkTokenOut: {
            bale_url: string;
            expires_at: string;
            telegram_url: string;
            token: string;
        };
        MarkPosted: {
            url?: string | null;
        };
        MeOut: {
            businesses: components["schemas"]["Membership"][];
            user: components["schemas"]["UserOut"];
        };
        MemberInvite: {
            display_name: string;
            powers?: ("project" | "publish" | "message" | "decide")[];
            role: "delegate" | "viewer";
        };
        MemberInviteOut: {
            expires_at: string;
            invite_url: string;
            member: components["schemas"]["MemberOut"];
        };
        MemberOut: {
            business_id: string;
            created_at: string;
            display_name: string;
            id: string;
            powers: string[];
            resana_user_id: string | null;
            role: string;
            status: string;
        };
        MemberPatch: {
            powers: ("project" | "publish" | "message" | "decide")[];
        };
        Membership: {
            business_id: string;
            name: string;
            pending_budgets: number;
            plan: string;
            powers: string[];
            role: "owner" | "delegate" | "viewer";
        };
        MemoryItemOut: {
            id: string;
            key: string;
            updated_at?: string | null;
            value: string;
        };
        MessageIn: {
            text: string;
        };
        Money: {
            amount: number;
            currency: "IRR";
        };
        NextAction: {
            kind: string;
            status: string;
        };
        NextStep: {
            kind: string;
            text: string;
        };
        NoteIn: {
            body: string;
        };
        NoteOut: {
            author_name: string;
            body: string;
            created_at: string;
            id: string;
        };
        NotificationsIO: {
            digest_at: string;
            digest_enabled: boolean;
            preferred_channel: "web" | "bale" | "telegram";
            quiet_end: string;
            quiet_start: string;
        };
        NotificationsPatch: {
            digest_at?: string | null;
            digest_enabled?: boolean | null;
            preferred_channel?: ("web" | "bale" | "telegram") | null;
            quiet_end?: string | null;
            quiet_start?: string | null;
        };
        OutcomeIn: {
            attended: boolean;
            note?: string | null;
        };
        OwnerChatIn: {
            action?: string | null;
            hire_id?: string | null;
            text: string;
        };
        Page_ActivityOut_: {
            items: components["schemas"]["ActivityOut"][];
            next_cursor?: string | null;
        };
        Page_CandidateListItem_: {
            items: components["schemas"]["CandidateListItem"][];
            next_cursor?: string | null;
        };
        PickIn: {
            slot_index: number;
        };
        PlanOut: {
            active_projects: number;
            concurrent_limit: number;
            credits: components["schemas"]["CreditOut"][];
            plan: string;
            prices: {
                [key: string]: components["schemas"]["Money"];
            };
            usage: {
                [key: string]: number;
            };
        };
        PoolAnswerIn: {
            join: boolean;
        };
        PoolAnswerOut: {
            business_name: string;
            expires_at: string | null;
            member: boolean;
        };
        PoolEntryOut: {
            band: string | null;
            candidate_id: string;
            city: string | null;
            display_name: string;
            expires_at: string;
            id: string;
            joined_at: string;
            last_invited_at: string | null;
            role_title: string;
            source_hire_id: string;
        };
        ProjectManager: {
            id: string;
            name: string;
        };
        ProposalOut: {
            candidate_id: string;
            display_name: string;
            slots: {
                [key: string]: string;
            }[];
        };
        ProposeIn: {
            candidate_ids?: string[] | null;
            kind: "in_person" | "phone" | "video";
            meeting_url?: string | null;
            place?: string | null;
        };
        ProposeOut: {
            approval_id: string | null;
            invite_text: string;
            pending_action_id: string;
            proposals: components["schemas"]["ProposalOut"][];
        };
        PublicCandidateOut: {
            business_name: string;
            can_withdraw: boolean;
            display_name: string;
            interview: {
                [key: string]: unknown;
            } | null;
            pool_offer: boolean;
            pool_until?: string | null;
            progress: {
                [key: string]: number;
            };
            role_title: string;
            session_state: string | null;
            status: "new" | "screening" | "screened" | "shortlisted" | "interview_scheduled" | "interviewed" | "hired" | "rejected" | "withdrawn";
            status_text: string;
            unsubscribed: boolean;
        };
        PublicFacts: {
            benefits: string[];
            business_name: string;
            days_hours: string;
            duties: string[];
            employment_type: string | null;
            insurance: boolean | null;
            location: string;
            nice_to_have: string[];
            requirements: string[];
            role_title: string;
            salary: string | null;
            start: string | null;
        };
        PublicJobOut: {
            anti_fraud: string;
            bale_url: string;
            body: string;
            code: string;
            facts: components["schemas"]["PublicFacts"];
            open: boolean;
            published_at: string | null;
            telegram_url: string;
            title: string;
        };
        PublicMessageIn: {
            action?: string | null;
            text: string;
        };
        PublicationCreate: {
            channel: ("resana" | "own_bale" | "own_telegram" | "boards") | ("divar" | "jobinja" | "e-estekhdam" | "karboom" | "jobvision" | "irantalent");
            mode?: ("companion" | "guided_manual") | null;
        };
        PublicationOut: {
            board_links?: {
                [key: string]: string;
            };
            channel: string;
            error: string | null;
            guide: {
                [key: string]: unknown;
            } | null;
            id: string;
            links: components["schemas"]["TrackingOut"][];
            mode: string;
            posted_at: string | null;
            status: string;
            synced_at?: string | null;
            tracking_code: string | null;
            url: string | null;
        };
        QuestionOut: {
            id: string;
            text: string;
            type: string;
        };
        QuestionsOut: {
            ad_version: number;
            items: components["schemas"]["ScreeningQuestionIO"][];
            needs_approval: boolean;
        };
        QuestionsPut: {
            items: components["schemas"]["ScreeningQuestionIO"][];
        };
        Receipt: {
            duplicate: boolean;
            job_id: string;
        };
        RefusalOut: {
            alternative: string;
            attribute: string;
            span: string;
        };
        RejectionConfirmIn: {
            candidate_ids: string[];
        };
        RejectionConfirmOut: {
            hire_state: "intake" | "salary" | "ad_draft" | "awaiting_publish_approval" | "published" | "collecting" | "screening" | "shortlist_ready" | "interviewing" | "deciding" | "paused" | "completed" | "cancelled";
            outcome: string | null;
            rejected: number;
        };
        RejectionPreviewItem: {
            candidate_id: string;
            display_name: string;
            message: string;
            status: string;
        };
        RejectionPreviewOut: {
            count: number;
            items: components["schemas"]["RejectionPreviewItem"][];
        };
        ReportIn: {
            captcha: components["schemas"]["CaptchaIn"];
            code: string;
            details?: string | null;
            reason: "asks_money" | "asks_otp" | "asks_id" | "fake_business" | "discriminatory" | "other";
        };
        RequestConfirmed: {
            id: string;
            link?: string | null;
            status: string;
        };
        ResanaOrgLink: {
            org_id: string;
        };
        SalaryOut: {
            currency: "IRR";
            in_words?: {
                [key: string]: string;
            };
            insurance?: boolean | null;
            max: number | null;
            min: number | null;
            negotiable: boolean;
            period: "monthly";
            sample_size?: number | null;
            source?: string | null;
            warning?: ("too_low" | "too_high") | null;
        };
        SalarySuggestionOut: {
            currency: "IRR";
            max: number | null;
            min: number | null;
            period: "monthly";
            place: string;
            sample_size: number;
            scope: string | null;
            source: string;
            sufficient: boolean;
            text: string;
            window_days: number;
        };
        ScheduleOut: {
            days: number[];
            employment_type: string | null;
            end: string | null;
            label: string;
            shift: string | null;
            start: string | null;
        };
        ScreeningQuestionIO: {
            criterion: string;
            expect?: {
                [key: string]: unknown;
            };
            key: string;
            options?: string[];
            order: number;
            text: string;
            type: "yes_no" | "choice" | "number" | "text";
            voice_allowed: boolean;
            weight: number;
        };
        ShortlistItemOut: {
            band: string;
            candidate_id: string;
            concerns: string[];
            display_name: string;
            owner_choice: ("interview" | "later" | "no") | null;
            rank: number;
            reasons: components["schemas"]["ShortlistReason"][];
            shortlist_item_id: string;
        };
        ShortlistOut: {
            generated_at: string | null;
            insufficient: boolean;
            items: components["schemas"]["ShortlistItemOut"][];
            ready_at?: string | null;
            rest_summary: string;
            screened_count: number;
            shortlist_id: string | null;
            suggestions?: string[];
        };
        ShortlistReason: {
            ref: {
                [key: string]: unknown;
            };
            text: string;
        };
        SortIn: {
            instruction?: string | null;
            items: components["schemas"]["SortItemIn"][];
            labels: components["schemas"]["AssistLabelIn"][];
            locale: "en" | "fa";
            product?: string | null;
            refresh: boolean;
            surface: string;
        };
        SortItemIn: {
            id: string;
            text: string;
        };
        SortOut: {
            cached: boolean;
            items: components["schemas"]["SortedItemOut"][];
            model: string | null;
            source: "model" | "rules";
        };
        SortedItemOut: {
            confidence: number;
            id: string;
            label: string | null;
            rationale: string;
        };
        StaffedHire: {
            candidate_id: string;
            name: string;
            starts: string;
        };
        StaffingBudget: {
            approver_name: string;
            assumptions: string;
            benefits_rial: number;
            branch: string;
            created_at: string;
            currency: "IRR";
            decided_at: string | null;
            decision_note: string | null;
            effective_from: string;
            hire_id: string;
            id: string;
            requester_name: string;
            role_title: string;
            salary_rial: number;
            seats: number;
            shift: "morning" | "afternoon" | "evening" | "night" | "rotating" | "full_day";
            status: "pending" | "approved" | "rejected";
        };
        StaffingDecision: {
            decision: "approve" | "reject";
            note?: string | null;
        };
        StaffingProposal: {
            assumptions: string;
            benefits_rial: number;
            branch: string;
            effective_from: string;
            salary_rial: number;
            shift: "morning" | "afternoon" | "evening" | "night" | "rotating" | "full_day";
        };
        StaffingReport: {
            active_hires: number;
            approved_seats: number;
            approver_name: string;
            as_of: string;
            branches: string[];
            is_approver: boolean;
            items: components["schemas"]["StaffingRow"][];
            mode: "coverage" | "pending" | "history";
            page: number;
            pages: number;
            pending_count: number;
            shortfall: number;
            today: string;
            total: number;
        };
        StaffingRow: {
            budget: components["schemas"]["StaffingBudget"];
            can_approve: boolean;
            hires: components["schemas"]["StaffedHire"][];
        };
        StatusOut: {
            detail?: string | null;
            status: string;
        };
        SummaryRow: {
            label: string;
            value: string;
        };
        SuspendIn: {
            reason: string;
        };
        SyncOut: {
            publication_id: string;
            queued: boolean;
            task_id: string;
        };
        TemplateIO: {
            approved_for_auto: boolean;
            body: string;
            kind: "ack" | "reviewing" | "invite" | "reminder" | "reject" | "hired";
        };
        TemplatesIO: {
            items: components["schemas"]["TemplateIO"][];
            tone: "friendly" | "formal";
        };
        TimelineItem: {
            actor: string;
            at: string;
            kind: string;
            summary: string;
        };
        TrackingOut: {
            clicks: number;
            code: string;
            completions: number;
            kind: string;
            starts: number;
            url: string;
        };
        TranscriptItem: {
            at: string;
            direction: "in" | "out";
            from_voice: boolean;
            text: string;
        };
        UserOut: {
            id: string;
            name?: string | null;
            phone_verified: boolean;
        };
        Variant: {
            body: string;
            title: string;
        };
        WebhookCreate: {
            description?: string | null;
            events?: ("niroo.hire.started" | "niroo.job.published" | "niroo.shortlist.ready" | "niroo.candidate.status_changed" | "niroo.hire.completed")[] | null;
            url: string;
        };
        WebhookCreated: {
            secret: string;
            webhook: components["schemas"]["WebhookOut"];
        };
        WebhookDeliveryOut: {
            attempts: number;
            created_at: string;
            delivered_at: string | null;
            event_id: string;
            event_type: string;
            id: string;
            last_error: string | null;
            last_status: number | null;
            next_attempt_at: string;
            status: string;
        };
        WebhookOut: {
            created_at: string;
            description: string | null;
            events: string[];
            failures: number;
            id: string;
            last_delivery_at: string | null;
            status: string;
            url: string;
        };
        WebhookTestOut: {
            delivered: boolean;
            error: string | null;
            event_id: string;
            status: number | null;
        };
        WeeklySlotIO: {
            end: string;
            start: string;
            weekday: number;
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
    list_activity_v1_activity_get: {
        parameters: {
            query?: {
                hire_id?: string | null;
                limit?: number;
                cursor?: string | null;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Page_ActivityOut_"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    undo_activity_v1_activity__item_id__undo_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivityOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    assist_page_v1_ai_assist_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssistIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    classify_items_v1_ai_classify_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SortIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SortOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_approvals_v1_approvals_get: {
        parameters: {
            query?: {
                status?: string;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_approval_v1_approvals__approval_id__get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                approval_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    confirm_request_v1_approvals__approval_id__confirm_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                approval_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequestConfirmed"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    decide_approval_v1_approvals__approval_id__decision_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                approval_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ApprovalDecisionIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalDecisionOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    checkout_v1_billing_checkout_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckoutIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckoutOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_plan_v1_billing_plan_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_business_v1_business_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BusinessOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_business_v1_business_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BusinessCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BusinessOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    patch_business_v1_business_patch: {
        parameters: {
            query?: never;
            header?: {
                "if-match"?: string | null;
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BusinessPatch"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BusinessOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_members_v1_business_members_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    invite_member_v1_business_members_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MemberInvite"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberInviteOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    accept_invite_v1_business_members_accept_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteAccept"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    read_invitation_v1_business_members_invitation_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteAccept"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    delete_member_v1_business_members__member_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                member_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    patch_member_v1_business_members__member_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                member_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MemberPatch"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    link_resana_org_v1_business_resana_org_put: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResanaOrgLink"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BusinessOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    answer_candidate_question_v1_candidate_questions__question_id__answer_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                question_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CandidateQuestionAnswer"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CandidateQuestionOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_candidate_v1_candidates__candidate_id__get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CandidateDetail"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    delete_candidate_v1_candidates__candidate_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    decide_v1_candidates__candidate_id__decisions_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DecisionIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DecisionOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_file_v1_candidates__candidate_id__files__file_id__get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
                file_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FileLinkOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    send_message_v1_candidates__candidate_id__messages_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MessageIn"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    add_note_v1_candidates__candidate_id__notes_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NoteIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NoteOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_transcript_v1_candidates__candidate_id__transcript_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                candidate_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TranscriptItem"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_channels_v1_channels_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChannelOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    connect_channel_v1_channels_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChannelCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChannelOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    channel_bots_v1_channels_bots_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BotsOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    disconnect_channel_v1_channels__channel_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                channel_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    owner_message_v1_chat_messages_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OwnerChatIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatReplyOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    owner_ticket_v1_chat_ticket_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatTicketOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    undo_decision_v1_decisions__decision_id__undo_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                decision_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_export_v1_exports_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExportIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_export_v1_exports__export_id__get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                export_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_hires_v1_hires_get: {
        parameters: {
            query?: {
                state?: ("active" | "open" | "paused" | "completed" | "cancelled" | "closed" | "all") | null;
                q?: string | null;
                stage?: ("intake" | "salary" | "ad_draft" | "awaiting_publish_approval" | "published" | "collecting" | "screening" | "shortlist_ready" | "interviewing" | "deciding" | "paused" | "completed" | "cancelled") | null;
                city?: string | null;
                capacity?: ("vacant" | "multiple" | "no_applicants") | null;
                pending?: boolean;
                sort?: "newest" | "oldest" | "role" | "closing";
                page?: number;
                limit?: number;
                cursor?: string | null;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HirePage"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_hire_v1_hires_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HireCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IntakeOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_hire_v1_hires__hire_id__get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    patch_hire_v1_hires__hire_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "if-match"?: string | null;
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HirePatch"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_ad_v1_hires__hire_id__ad_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    put_ad_v1_hires__hire_id__ad_put: {
        parameters: {
            query?: never;
            header?: {
                "if-match"?: string | null;
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AdPut"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    approve_ad_v1_hires__hire_id__ad_approve_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    regenerate_ad_v1_hires__hire_id__ad_regenerate_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AdRegenerate"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    ad_versions_v1_hires__hire_id__ad_versions_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdVersionOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    submit_budget_v1_hires__hire_id__budgets_post: {
        parameters: {
            query?: never;
            header?: {
                "if-match"?: string | null;
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StaffingProposal"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StaffingBudget"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    cancel_hire_v1_hires__hire_id__cancel_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_questions_v1_hires__hire_id__candidate_questions_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CandidateQuestionOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_candidates_v1_hires__hire_id__candidates_get: {
        parameters: {
            query?: {
                status?: string | null;
                band?: string | null;
                source?: string | null;
                completed?: boolean | null;
                q?: string | null;
                limit?: number;
                cursor?: string | null;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Page_CandidateListItem_"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    add_candidate_v1_hires__hire_id__candidates_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CandidateCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CandidateCreateOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    hire_companion_v1_hires__hire_id__companion_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireCompanionOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    duplicate_hire_v1_hires__hire_id__duplicate_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    preview_kadr_v1_hires__hire_id__export_to_kadr_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DraftReview"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    export_to_kadr_v1_hires__hire_id__export_to_kadr_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Confirmation"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Receipt"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    extend_hire_v1_hires__hire_id__extend_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    forward_v1_hires__hire_id__forwards_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_forward_v1_hires__hire_id__forwards_post"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CandidateListItem"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    answer_intake_v1_hires__hire_id__intake_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IntakeAnswer"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IntakeOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    propose_v1_hires__hire_id__interview_slots_propose_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProposeIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposeOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    kadr_status_v1_hires__hire_id__kadr_status_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KadrStatus"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_links_v1_hires__hire_id__links_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TrackingOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    pause_hire_v1_hires__hire_id__pause_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    poster_v1_hires__hire_id__poster_get: {
        parameters: {
            query?: {
                size?: "a4" | "a5";
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_publications_v1_hires__hire_id__publications_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicationOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    add_publication_v1_hires__hire_id__publications_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublicationCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    rejections_confirm_v1_hires__hire_id__rejections_confirm_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RejectionConfirmIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RejectionConfirmOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    rejections_preview_v1_hires__hire_id__rejections_preview_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RejectionPreviewOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    resume_hire_v1_hires__hire_id__resume_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    salary_suggestion_v1_hires__hire_id__salary_suggestion_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SalarySuggestionOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_questions_v1_hires__hire_id__screening_questions_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionsOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    put_questions_v1_hires__hire_id__screening_questions_put: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["QuestionsPut"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionsOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_shortlist_v1_hires__hire_id__shortlist_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ShortlistOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    refresh_shortlist_v1_hires__hire_id__shortlist_refresh_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ShortlistOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    stop_collecting_v1_hires__hire_id__stop_collecting_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    hire_summary_v1_hires__hire_id__summary_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HireSummaryOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_insights_v1_insights_get: {
        parameters: {
            query?: {
                days?: 30 | 90 | 365;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InsightsOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_interviews_v1_interviews_get: {
        parameters: {
            query?: {
                hire_id?: string | null;
                status?: string | null;
                from?: string | null;
                to?: string | null;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InterviewOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_interview_v1_interviews_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InterviewCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InterviewOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    patch_interview_v1_interviews__interview_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "if-match"?: string | null;
                "x-resana-org"?: string | null;
            };
            path: {
                interview_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InterviewPatch"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InterviewOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    interview_ics_v1_interviews__interview_id__ics_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                interview_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    interview_outcome_v1_interviews__interview_id__outcome_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                interview_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OutcomeIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InterviewOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_me_v1_me_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_link_token_v1_me_link_tokens_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LinkTokenOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_memory_v1_memory_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemoryItemOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    delete_memory_v1_memory__item_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    abuse_reports_v1_ops_abuse_reports_get: {
        parameters: {
            query?: {
                status?: string | null;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AbuseReportOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    reinstate_v1_ops_businesses__business_id__reinstate_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                business_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SuspendIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    suspend_v1_ops_businesses__business_id__suspend_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                business_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SuspendIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    fairness_checks_list_v1_ops_fairness_checks_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FairnessCheckOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    fairness_check_run_v1_ops_fairness_checks_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FairnessCheckOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    fairness_v1_ops_fairness_samples_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    fairness_survey_v1_ops_fairness_survey_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FairnessSurveyOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    trace_v1_ops_hires__hire_id__trace_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                hire_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_pool_v1_pool_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PoolEntryOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    remove_pool_entry_v1_pool__entry_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    apply_v1_public_apply__code__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ApplyIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApplyOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_status_v1_public_candidates__token__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicCandidateOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_chat_ticket_v1_public_candidates__token__chat_ticket_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatTicketOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_data_request_v1_public_candidates__token__data_request_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DataRequestIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DataRequestOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_data_verify_v1_public_candidates__token__data_request_verify_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DataVerifyIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_review_v1_public_candidates__token__human_review_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublicMessageIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_interview_v1_public_candidates__token__interview_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    } | null;
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_cancel_v1_public_candidates__token__interview_cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    } | null;
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_confirm_v1_public_candidates__token__interview_confirm_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    } | null;
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_ics_v1_public_candidates__token__interview_ics_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_pick_v1_public_candidates__token__interview_pick_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PickIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    } | null;
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_reschedule_v1_public_candidates__token__interview_reschedule_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    } | null;
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_message_v1_public_candidates__token__messages_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublicMessageIn"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_pool_v1_public_candidates__token__pool_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PoolAnswerIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PoolAnswerOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_unsubscribe_v1_public_candidates__token__unsubscribe_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_upload_v1_public_candidates__token__uploads_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_candidate_upload_v1_public_candidates__token__uploads_post"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    candidate_withdraw_v1_public_candidates__token__withdraw_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_captcha_v1_public_captcha_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CaptchaOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_job_v1_public_jobs__code__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicJobOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    zarinpal_return_v1_public_payments_zarinpal_get: {
        parameters: {
            query: {
                payment: string;
                Authority: string;
                Status: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            303: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    report_v1_public_reports_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReportIn"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StatusOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    track_v1_public_t__code__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                code: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            307: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    remove_publication_v1_publications__publication_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                publication_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    mark_posted_v1_publications__publication_id__mark_posted_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                publication_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MarkPosted"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicationOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    sync_publication_v1_publications__publication_id__sync_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                publication_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SyncOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_autonomy_v1_settings_autonomy_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AutonomyIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    put_autonomy_v1_settings_autonomy_put: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AutonomyIO"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AutonomyIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_availability_v1_settings_availability_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AvailabilityOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    put_availability_v1_settings_availability_put: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AvailabilityIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AvailabilityOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_calendar_v1_settings_calendar_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CalendarIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    put_calendar_v1_settings_calendar_put: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CalendarIO"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CalendarIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_notifications_v1_settings_notifications_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotificationsIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    patch_notifications_v1_settings_notifications_patch: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NotificationsPatch"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotificationsIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_templates_v1_settings_templates_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TemplatesIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    put_templates_v1_settings_templates_put: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TemplatesIO"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TemplatesIO"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    choose_v1_shortlist_items__item_id__choice_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChoiceIn"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChoiceOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_webhooks_v1_webhooks_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_webhook_v1_webhooks_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WebhookCreate"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookCreated"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    delete_webhook_v1_webhooks__webhook_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                webhook_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    webhook_deliveries_v1_webhooks__webhook_id__deliveries_get: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                webhook_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookDeliveryOut"][];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    test_webhook_v1_webhooks__webhook_id__test_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                webhook_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookTestOut"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    workforce_report_v1_workforce_get: {
        parameters: {
            query?: {
                mode?: "coverage" | "pending" | "history";
                as_of?: string | null;
                branch?: string | null;
                shift?: ("morning" | "afternoon" | "evening" | "night" | "rotating" | "full_day") | null;
                hire_id?: string | null;
                page?: number;
            };
            header?: {
                "x-resana-org"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StaffingReport"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    decide_budget_v1_workforce__plan_id__decision_post: {
        parameters: {
            query?: never;
            header?: {
                "x-resana-org"?: string | null;
            };
            path: {
                plan_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StaffingDecision"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StaffingBudget"];
                };
            };
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": {
                        code: string;
                        detail?: string | null;
                        instance?: string | null;
                        status: number;
                        title: string;
                        trace_id?: string | null;
                        type: string;
                    } & {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
}
