FROM localhost/docx-render:0.25.0
RUN apk add --no-cache bash make poppler-utils py3-yaml jq
ARG CLAUDE_VERSION=2.1.331
ARG CLAUDE_SHA512=2d92d4e2f4e6ccd784c4b8bafa89bd1668a741ffcf78039eea5dd82e9d9c5284c0f88e7fb4050c7a857dc52903ce57aba1c1abcb82e27cca53ed03eb73e50e1c
RUN wget -qO /tmp/cc.tgz "https://registry.npmjs.org/@anthropic-ai/claude-code-linux-x64-musl/-/claude-code-linux-x64-musl-${CLAUDE_VERSION}.tgz" \
 && echo "$CLAUDE_SHA512  /tmp/cc.tgz" | sha512sum -c - \
 && tar -C /usr/local/bin --strip-components=1 -xzf /tmp/cc.tgz package/claude \
 && rm /tmp/cc.tgz && claude --version
ENV HOME=/tmp/home CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_AUTOUPDATER=1
USER 65534:65534
WORKDIR /case
ENTRYPOINT ["/usr/local/bin/claude"]
