# PACN Reference Runtime

An isolated, informative reference implementation used to validate PACN protocol behavior against the accepted normative specifications.

## Status

- Scope: MVP v1, first vertical slice — `MVP-CONF-004` version compatibility.
- Profile: `pacn:mvp-protocol-v1/0.1.0`.
- This repository is not the PACN specification and does not define new normative behavior.
- The implementation is for local, disposable conformance testing only. It is not production-ready and must not be exposed to public networks.
- Future changes are developed on focused branches and submitted as Draft pull requests. No automatic merge.

## First vertical slice

The initial implementation will exercise the first PACN profile fixture through an actual local protocol endpoint and a black-box Adapter:

`Fixture → PACN Runner → Adapter → HTTP test profile → Reference Runtime → observed response/evidence`

HTTP is an implementation-specific local test transport, not a PACN requirement. The Adapter must use the public test protocol surface; it must not synthesize expected outcomes.

## Scope boundaries

Included:
- Exact profile and required contract-version declaration.
- Discovery of the supported profile/version set.
- Protected-request compatibility validation before application processing.
- Explicit rejection for unsupported profile/contract combinations.
- Test-only, read-only evidence sufficient to prove whether the application handler was reached.
- Automated local tests and reproducible instructions.

Excluded:
- Production deployment, public service exposure, home devices, private networks and real credentials.
- Full PACN Security/mTLS, Task, Worker, Scheduler, Artifact or Executor implementations.
- Any claim of full-profile conformance or interoperability.
- Changes to the PACN specification repository.

## Baseline

The exact Profile and Contract versions are pinned in `docs/implementation-scope.md`. Normative semantics are sourced from the PACN repository and are not copied here as alternate specifications.
