# syntax=docker/dockerfile:1.7

FROM rust:1.96.0-slim-bookworm@sha256:4732ca96fd086cb9be682050c3f0176288eebaac2b80aa2bcefccfaf198e1950 AS native-builder

WORKDIR /build

COPY Cargo.toml Cargo.lock rust-toolchain.toml ./
COPY crates ./crates
COPY fixtures ./fixtures

RUN cargo build --locked --release -p constraintguard-cli

FROM python:3.12.13-slim-bookworm@sha256:d50fb7611f86d04a3b0471b46d7557818d88983fc3136726336b2a4c657aa30b AS runtime

ARG OCI_VERSION=dev
ARG OCI_REVISION=unknown

LABEL org.opencontainers.image.title="ConstraintGuard" \
      org.opencontainers.image.description="Experimental local molecular distance-constraint checker" \
      org.opencontainers.image.url="https://constraintguard.lyfar.com" \
      org.opencontainers.image.documentation="https://github.com/lyfar/constraintguard/blob/main/docs/distribution.md" \
      org.opencontainers.image.source="https://github.com/lyfar/constraintguard" \
      org.opencontainers.image.vendor="ConstraintGuard contributors" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${OCI_VERSION}" \
      org.opencontainers.image.revision="${OCI_REVISION}"

ENV CONSTRAINTGUARD_NATIVE=/usr/local/libexec/constraintguard-cli \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/opt/constraintguard/src \
    PYTHONUNBUFFERED=1

WORKDIR /opt/constraintguard

COPY src ./src
COPY contracts ./contracts
COPY fixtures ./fixtures
COPY examples ./examples
COPY LICENSE ATTRIBUTION.md THIRD_PARTY_NOTICES.md ./
COPY --from=native-builder /build/target/release/constraintguard-cli /usr/local/libexec/constraintguard-cli
COPY --chmod=0555 scripts/container-constraintguard /usr/local/bin/constraintguard

RUN chmod 0555 /usr/local/libexec/constraintguard-cli \
    && mkdir /work \
    && chown 65532:65532 /work

USER 65532:65532
WORKDIR /work

ENTRYPOINT ["/usr/local/bin/constraintguard"]
CMD ["--help"]
