variable "NATIVE_BY_DIGEST" { default = "false" }
variable "REGISTRY" {
  default = "ghcr.io/resana-ai/niroo"
}

variable "VERSION" {
  default = "dev"
}

group "default" {
  targets = ["api", "agent", "chat", "sourcing", "identity", "web"]
}

target "_python" {
  context    = "."
  dockerfile = "deploy/docker/python.Dockerfile"
  platforms  = ["linux/amd64", "linux/arm64"]
}

target "api" {
  inherits = ["_python"]
  args     = { SERVICE = "api" }
  tags     = ["${REGISTRY}/api:${VERSION}"]
}

target "agent" {
  inherits = ["_python"]
  args     = { SERVICE = "agent" }
  tags     = ["${REGISTRY}/agent:${VERSION}"]
}

target "chat" {
  inherits = ["_python"]
  args     = { SERVICE = "chat" }
  tags     = ["${REGISTRY}/chat:${VERSION}"]
}

target "sourcing" {
  inherits = ["_python"]
  args     = { SERVICE = "sourcing" }
  tags     = ["${REGISTRY}/sourcing:${VERSION}"]
}

target "identity" {
  inherits = ["_python"]
  args     = { SERVICE = "identity" }
  tags     = ["${REGISTRY}/identity:${VERSION}"]
}

target "web" {
  context    = "."
  dockerfile = "deploy/docker/web.Dockerfile"
  platforms  = ["linux/amd64", "linux/arm64"]
  tags       = NATIVE_BY_DIGEST == "true" ? [] : ["${REGISTRY}/web:${VERSION}"]
}
