FROM alpine:3.23

ARG ALPINE_MIRROR=https://mirrors.huaweicloud.com/alpine
RUN printf '%s/v3.23/main\n%s/v3.23/community\n' "$ALPINE_MIRROR" "$ALPINE_MIRROR" > /etc/apk/repositories \
 && apk add --no-cache gcompat libreoffice font-noto-cjk font-liberation

COPY --chmod=0755 docx /usr/local/bin/docx
RUN docx --version && soffice --version

ENV HOME=/tmp
ENTRYPOINT ["/usr/local/bin/docx"]
