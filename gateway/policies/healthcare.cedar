// Cedar Policy for Healthcare AI Agents - AgentCore Gateway Tool Access Control
//
// Defines fine-grained, role-based access control for healthcare agent tools.
// Enforced by AgentCore Gateway intercepting tool calls before execution.
//
// ROLES (mapped from Cognito custom:role attribute via Pre-Token Lambda):
//   - radiologist: Full access to ACR guidelines and radiology validation
//   - billing_specialist: Full access to billing tools
//   - clinician: Access to guidelines search and patient similarity
//   - admin: Full access to all tools
//
// TOOL TARGETS (AgentCore Gateway tool target names):
//   - acr-tool-target___search_medical_guidelines
//   - acr-tool-target___validate_radiology_report
//   - fhir-tool-target___find_similar_patients
//   - billing-tool-target___query_medical_billing
//   - billing-tool-target___calculate_supply_costs
//   - billing-tool-target___check_authorization_requirements
//
// {{GATEWAY_ARN}} is replaced at deploy time by CDK/CloudFormation.
//
// Statements are separated by ---POLICY--- marker (one create_policy call per statement).

// ============================================================================
// POLICY 1: ACR Guidelines Search - accessible by radiologist, clinician, admin
// ============================================================================
// All clinical staff can search medical guidelines for evidence-based decisions.
permit(
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"acr-tool-target___search_medical_guidelines",
  resource == AgentCore::Gateway::"{{GATEWAY_ARN}}"
)
when {
  principal.hasTag("role") &&
  (principal.getTag("role") == "radiologist" ||
   principal.getTag("role") == "clinician" ||
   principal.getTag("role") == "admin")
};
---POLICY---
// ============================================================================
// POLICY 2: Radiology Report Validation - radiologist and admin only
// ============================================================================
// Only qualified radiologists can validate radiology reports against ACR standards.
// This prevents unqualified staff from making clinical imaging decisions.
permit(
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"acr-tool-target___validate_radiology_report",
  resource == AgentCore::Gateway::"{{GATEWAY_ARN}}"
)
when {
  principal.hasTag("role") &&
  (principal.getTag("role") == "radiologist" ||
   principal.getTag("role") == "admin")
};
---POLICY---
// ============================================================================
// POLICY 3: Patient Similarity Search - clinician and admin only
// ============================================================================
// Patient data access requires clinical role. Enforces need-to-know principle.
permit(
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"fhir-tool-target___find_similar_patients",
  resource == AgentCore::Gateway::"{{GATEWAY_ARN}}"
)
when {
  principal.hasTag("role") &&
  (principal.getTag("role") == "clinician" ||
   principal.getTag("role") == "admin")
};
---POLICY---
// ============================================================================
// POLICY 4: Medical Billing Query - billing_specialist, clinician, admin
// ============================================================================
// CPT code lookup and fee schedules are accessible to billing and clinical staff.
permit(
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"billing-tool-target___query_medical_billing",
  resource == AgentCore::Gateway::"{{GATEWAY_ARN}}"
)
when {
  principal.hasTag("role") &&
  (principal.getTag("role") == "billing_specialist" ||
   principal.getTag("role") == "clinician" ||
   principal.getTag("role") == "admin")
};
---POLICY---
// ============================================================================
// POLICY 5: Supply Cost Calculation - billing_specialist and admin only
// ============================================================================
// Detailed cost calculations restricted to billing specialists to prevent
// unauthorized financial estimates that could be shared with patients.
permit(
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"billing-tool-target___calculate_supply_costs",
  resource == AgentCore::Gateway::"{{GATEWAY_ARN}}"
)
when {
  principal.hasTag("role") &&
  (principal.getTag("role") == "billing_specialist" ||
   principal.getTag("role") == "admin")
};
---POLICY---
// ============================================================================
// POLICY 6: Authorization Requirements Check - billing_specialist and admin
// ============================================================================
// Prior authorization checking restricted to billing team who manage the
// approval workflow with insurance providers.
permit(
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"billing-tool-target___check_authorization_requirements",
  resource == AgentCore::Gateway::"{{GATEWAY_ARN}}"
)
when {
  principal.hasTag("role") &&
  (principal.getTag("role") == "billing_specialist" ||
   principal.getTag("role") == "admin")
};
