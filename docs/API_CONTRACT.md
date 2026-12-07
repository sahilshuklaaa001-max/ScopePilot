# ScopePilot API contract

This is the shared v1 contract for frontend and backend implementation. JSON uses UTF-8 and snake_case. Endpoints are relative to the backend origin; requests with bodies use `Content-Type: application/json`, and responses use `application/json`. No authentication or persistent storage is assumed. Clients should treat text as untrusted content.

## Endpoints

| Method and path | Request | Success |
| --- | --- | --- |
| GET /health | No body | HTTP 200, `HealthResponse` |
| POST /api/analyze | `AnalyzeRequest` | HTTP 200, `AnalysisResponse` |
| POST /api/clarify | `ClarifyRequest` | HTTP 200, updated `AnalysisResponse` |

All error responses use `ErrorResponse`: HTTP 400 for malformed JSON, 422 for schema or semantic validation failures, and 500 for unexpected processing failures. An unavailable or failed AI provider returns 502 with the same error shape. Error messages must not expose keys or internal stack traces.

## Evidence and clarification rules

Evidence items identify their source with `source_type` and `source_id`. The original request has the fixed source ID `original`; each clarification answer is another immutable source, identified by its unique `id`. `quote` must be a nonempty exact, case-sensitive substring of that source's text, including punctuation and whitespace. A confirmed or unclear requirement must have at least one verified quote; a missing requirement must have an empty evidence array. Verify every quote before returning a response; omit unsupported claims or classify the requirement as missing, and add a warning when verification fails. Evidence proves a quotation exists, not that an interpretation is correct.

`POST /api/clarify` is stateless: send the complete previous analysis and one or more new answers. Each answer references a question in that previous analysis, has a new unique ID and includes the client's verbatim text. The server must preserve `original_request` and all prior `clarification_history` entries unchanged and append the new answers in order. It must retain original evidence on requirements that remain applicable, add evidence from answers where applicable, and recompute requirements, graph, questions, checklist, brief and warnings. A newly confirmed requirement must cite a supporting source. Never replace the original request with a summary. The client must retain the latest full response for the next clarification round; there is no server-side session. IDs for surviving requirements and graph nodes should remain stable across revisions. New questions may replace resolved questions. Reject unknown question IDs, duplicate answer IDs, or evidence that does not match its indicated source with HTTP 422.

## Graph and scoring

Nodes of type `decision` represent unresolved client decisions; `component` nodes represent potentially affected project components. Directed edges point from an upstream node to a potentially affected downstream node, and explain the potential relationship; components may lead to other components or decisions. Node and edge IDs are unique within their respective arrays, edge endpoints must exist, and self-edges are invalid. Graphs may contain cycles; traversal must use a visited set.

Each question references one decision node. Its `criticality` is an integer from 1 (low) to 3 (high). Count distinct reachable nodes of type `component` by following outgoing edges from that decision; count each component once even if multiple paths reach it. Do not count decisions or the starting node. Set `reachable_affected_components` to the full count and `priority` to `2 * criticality + min(5, reachable_affected_components)`. Higher scores come first; break ties by question ID in ascending lexicographic order. An edge describes potential impact, not a guaranteed outcome.

## Complete JSON schemas

The following single JSON Schema document uses draft 2020-12. Endpoint request and response schemas are in `$defs`; validate against the relevant definition. Every property listed in `required` is mandatory, including arrays that can be empty. No additional properties are allowed. Semantic constraints above apply in addition to JSON Schema.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://scopepilot.local/schemas/api-v1.json",
  "$defs": {
    "NonEmpty": {"type": "string", "minLength": 1, "pattern": "\\S"},
    "Id": {"type": "string", "minLength": 1, "pattern": "^[A-Za-z0-9][A-Za-z0-9_-]*$"},
    "HealthResponse": {
      "type": "object", "additionalProperties": false, "required": ["status"],
      "properties": {"status": {"const": "ok"}}
    },
    "ErrorResponse": {
      "type": "object", "additionalProperties": false, "required": ["error"],
      "properties": {"error": {"type": "object", "additionalProperties": false, "required": ["code", "message"], "properties": {"code": {"$ref": "#/$defs/NonEmpty"}, "message": {"$ref": "#/$defs/NonEmpty"}}}}
    },
    "AnalyzeRequest": {
      "type": "object", "additionalProperties": false, "required": ["original_request"],
      "properties": {"original_request": {"$ref": "#/$defs/NonEmpty"}}
    },
    "Answer": {
      "type": "object", "additionalProperties": false, "required": ["id", "question_id", "answer"],
      "properties": {"id": {"$ref": "#/$defs/Id"}, "question_id": {"$ref": "#/$defs/Id"}, "answer": {"$ref": "#/$defs/NonEmpty"}}
    },
    "ClarifyRequest": {
      "type": "object", "additionalProperties": false, "required": ["previous_analysis", "answers"],
      "properties": {"previous_analysis": {"$ref": "#/$defs/AnalysisResponse"}, "answers": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/Answer"}}}
    },
    "Evidence": {
      "type": "object", "additionalProperties": false, "required": ["source_type", "source_id", "quote"],
      "properties": {"source_type": {"enum": ["original_request", "clarification"]}, "source_id": {"$ref": "#/$defs/Id"}, "quote": {"$ref": "#/$defs/NonEmpty"}}
    },
    "Requirement": {
      "type": "object", "additionalProperties": false, "required": ["id", "description", "status", "evidence"],
      "properties": {"id": {"$ref": "#/$defs/Id"}, "description": {"$ref": "#/$defs/NonEmpty"}, "status": {"enum": ["confirmed", "unclear", "missing"]}, "evidence": {"type": "array", "items": {"$ref": "#/$defs/Evidence"}}},
      "allOf": [
        {"if": {"properties": {"status": {"const": "missing"}}, "required": ["status"]}, "then": {"properties": {"evidence": {"maxItems": 0}}}},
        {"if": {"properties": {"status": {"enum": ["confirmed", "unclear"]}}, "required": ["status"]}, "then": {"properties": {"evidence": {"minItems": 1}}}}
      ]
    },
    "Node": {
      "type": "object", "additionalProperties": false, "required": ["id", "type", "label", "description"],
      "properties": {"id": {"$ref": "#/$defs/Id"}, "type": {"enum": ["decision", "component"]}, "label": {"$ref": "#/$defs/NonEmpty"}, "description": {"$ref": "#/$defs/NonEmpty"}}
    },
    "Edge": {
      "type": "object", "additionalProperties": false, "required": ["id", "source", "target", "explanation"],
      "properties": {"id": {"$ref": "#/$defs/Id"}, "source": {"$ref": "#/$defs/Id"}, "target": {"$ref": "#/$defs/Id"}, "explanation": {"$ref": "#/$defs/NonEmpty"}}
    },
    "Graph": {
      "type": "object", "additionalProperties": false, "required": ["nodes", "edges"],
      "properties": {"nodes": {"type": "array", "items": {"$ref": "#/$defs/Node"}}, "edges": {"type": "array", "items": {"$ref": "#/$defs/Edge"}}}
    },
    "Question": {
      "type": "object", "additionalProperties": false, "required": ["id", "question", "decision_node_id", "criticality", "reachable_affected_components", "priority"],
      "properties": {"id": {"$ref": "#/$defs/Id"}, "question": {"$ref": "#/$defs/NonEmpty"}, "decision_node_id": {"$ref": "#/$defs/Id"}, "criticality": {"type": "integer", "minimum": 1, "maximum": 3}, "reachable_affected_components": {"type": "integer", "minimum": 0}, "priority": {"type": "integer", "minimum": 2, "maximum": 11}}
    },
    "Deliverable": {
      "type": "object", "additionalProperties": false, "required": ["id", "description", "completed"],
      "properties": {"id": {"$ref": "#/$defs/Id"}, "description": {"$ref": "#/$defs/NonEmpty"}, "completed": {"type": "boolean"}}
    },
    "AnalysisResponse": {
      "type": "object", "additionalProperties": false,
      "required": ["original_request", "project_title", "project_objective", "requirements", "dependency_graph", "clarification_questions", "deliverables_checklist", "project_brief", "warnings", "clarification_history"],
      "properties": {
        "original_request": {"$ref": "#/$defs/NonEmpty"},
        "project_title": {"$ref": "#/$defs/NonEmpty"},
        "project_objective": {"$ref": "#/$defs/NonEmpty"},
        "requirements": {"type": "array", "items": {"$ref": "#/$defs/Requirement"}},
        "dependency_graph": {"$ref": "#/$defs/Graph"},
        "clarification_questions": {"type": "array", "items": {"$ref": "#/$defs/Question"}},
        "deliverables_checklist": {"type": "array", "items": {"$ref": "#/$defs/Deliverable"}},
        "project_brief": {"$ref": "#/$defs/NonEmpty"},
        "warnings": {"type": "array", "items": {"$ref": "#/$defs/NonEmpty"}},
        "clarification_history": {"type": "array", "items": {"$ref": "#/$defs/Answer"}}
      }
    }
  }
}
```

All IDs are unique within their entity type, including answer IDs across history and new answers. `original` is reserved for the original request source and cannot be an answer ID. A source with type `original_request` must use ID `original`; a source with type `clarification` must reference an answer in `clarification_history`. An initial analysis has an empty `clarification_history`. Checklist entries describe proposed deliverables, and `completed` is a user-editable checklist state, not proof of delivery.

Example calls:

```json
{"original_request":"We need a website where customers can book classes."}
```

For clarification, send `{"previous_analysis": <complete prior AnalysisResponse>, "answers": [{"id":"answer-1","question_id":"question-1","answer":"Customers should pay online."}]}`, replacing the placeholder with the actual JSON object and using an existing question ID. The sample response in `sample-response.json` is a complete success payload, not a request.
