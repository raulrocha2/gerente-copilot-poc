FROM golang:1.24.6-bookworm@sha256:ab1d1823abb55a9504d2e3e003b75b36dbeb1cbcc4c92593d85a84ee46becc6c AS test
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
CMD ["go", "test", "-race", "./..."]

FROM test AS build
RUN CGO_ENABLED=1 go build -mod=readonly -trimpath -o /out/mcp-server .

FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e AS runtime
RUN groupadd --gid 10001 copilot && useradd --uid 10001 --gid 10001 --no-create-home copilot && mkdir /data && chown copilot:copilot /data
COPY --from=build /out/mcp-server /usr/local/bin/mcp-server
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s CMD ["mcp-server", "--healthcheck"]
ENTRYPOINT ["mcp-server"]
