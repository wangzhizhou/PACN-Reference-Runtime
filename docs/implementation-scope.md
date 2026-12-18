# Implementation Scope — MVP-CONF-004

- Status: implementation slice, reviewable draft
- Profile: `pacn:mvp-protocol-v1/0.1.0`
- Profile scenario: `MVP-CONF-004`
- Fixture: `PACN-MVP-MVP-CONF-004`
- Normative source repository: [wangzhizhou/PACN](https://github.com/wangzhizhou/PACN)
- Source baseline commit: `0f8bee1ab17f47143dbddb62bc92f35e90875902`
- Fixture path: `fixtures/mvp-v1/profile/mvp-conf-004.json`
- Communication Specification: `0.1.0`
- Security Specification: `0.1.0`
- Node Specification: `0.1.13`
- Capability Specification: `0.1.8`
- Task Specification: `0.1.22`
- Common Error Model: `0.1.4`
- Scheduling, Execution, Communication and Artifact: `0.1.0`

## In-scope behavior

1. Declare the exact supported MVP Profile and nine required Contract versions.
2. Expose a discovery response over a local implementation-specific test transport.
3. Check the request's complete Profile and required Contract version set before dispatching to application processing.
4. Accept the exact supported set.
5. Reject unsupported Profile or Contract versions, including a missing required Contract or an unknown required semantic field, with Common Error Model category `unsupported_contract`.
6. Provide isolated test evidence showing whether the application handler was entered.

## Transport and test surface

This reference slice uses HTTP over loopback only:

- `GET /v1/discovery` — advertises the implementation's Profile and Contract versions.
- `POST /v1/protected` — compatibility gate followed by a minimal application handler.
- `POST /__test__/reset` — test-only state reset.
- `GET /__test__/evidence` — test-only read-only application-handler counter.

HTTP paths, JSON encoding and the test-only endpoints are implementation details; they are not PACN wire requirements. Where this slice emits a PACN Common Error Model category over HTTP, it still follows the MVP Profile's mandatory HTTP status mapping (`unsupported_contract` → 415). The adapter starts the runtime bound to `127.0.0.1`; the server refuses non-loopback binds.

The evidence endpoint is not a production management API. It exists only in this disposable reference test process and exposes no credentials, user data or implementation database.

## Compatibility rule

The MVP Profile is accepted only when:

- Profile ID and version exactly match the pinned MVP Profile; and
- the complete required Contract version map exactly matches all nine pinned versions.

Any unsupported, mismatched or missing required version is rejected before application dispatch. The rejection uses `unsupported_contract`, identifies `contract_compatibility` as the validation phase, and maps to HTTP 415 under the MVP Profile.

The implementation does not perform version translation, best-effort downgrade, or implicit compatibility inference.

## Explicit non-goals

- Implementing authentication, mTLS, credential issuance, authorization policy or Security Authority behavior.
- Implementing Node enrollment, Task submission, scheduling, execution, Worker leases or Artifact transfer.
- Proving OS isolation, resource limits, network-egress controls or production audit retention.
- Production service deployment, public binding, real credentials, household devices or private-network changes.
- Claiming complete MVP Profile conformance: the fixture package contains only a subset of the 536 mandatory requirement IDs.

## Acceptance evidence

The slice is acceptable when:

- The PACN Runner invokes the real Adapter process.
- The Adapter starts a separate Reference Runtime process and uses its HTTP protocol surface.
- The supported case is accepted and increments the application-handler counter exactly once.
- Unsupported Profile, unsupported Node/other required Contract versions, a missing required Contract and an unknown required semantic field are rejected with `unsupported_contract`.
- Each rejected case leaves the application-handler counter unchanged.
- The Runner marks the fixture pass while the overall profile report remains `incomplete` due to missing mandatory coverage.

## Conformance evidence classification

This repository currently implements a **local semantic test harness**, not the normative PACN public protocol interface. Its `/v1/discovery` and `/v1/protected` routes are private test-transport endpoints. They do not implement the Profile's `GET /.well-known/pacn` Discovery binding, `POST /pacn/v1/messages` Envelope binding, TLS 1.3/mTLS requirements, or schema-conforming ErrorResponse.

Consequently, a passing CONF-004 run in this repository is harness-level semantic evidence only. It MUST NOT be reported as implementation-conformance evidence under the PACN Adapter Integration Contract, which requires the Adapter to exercise the same public protocol surface used by an ordinary PACN client/Worker.

A protocol-conformance implementation of CONF-004 requires a separately reviewed scope covering the normative Discovery and protected-message bindings. The current local HTTP harness remains useful for isolated compatibility-gate tests, but it does not substitute for that implementation.
