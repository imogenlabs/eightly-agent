<p align="center">
  <img src="https://eight.ly/octopus-192.webp" alt="Eight.ly" width="120">
</p>

<h1 align="center">Eight.ly Agent</h1>

**Manage Docker on any machine from your [Eight.ly OS](https://eight.ly) dashboard.**

[Eight.ly OS](https://eight.ly) is a homelab operating system. Put the agent on any Linux, macOS or Windows machine running Docker, and its containers, logs, consoles and volumes show up in Eight.ly OS next to the ones on the box itself.

[![Release](https://img.shields.io/github/v/release/imogenlabs/eightly-agent?style=flat-square&label=release&color=18181b)](https://github.com/imogenlabs/eightly-agent/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/imogenlabs/eightly-agent/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/imogenlabs/eightly-agent/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-18181b?style=flat-square)](LICENSE)

**[Docs](https://wiki.eight.ly/guides/agent/)** · **[Install](https://wiki.eight.ly/guides/agent/installation/)** · **[Releases](https://github.com/imogenlabs/eightly-agent/releases)** · **[Security](SECURITY.md)** · **[Eight.ly OS](https://eight.ly)**

<br />

<!-- DEMO: replaced by the screen recording once it is uploaded -->
<img src="docs/images/agent-environments.webp" alt="Eight.ly OS listing two remote hosts connected through the agent" width="100%" />

## Connect a host in three steps

1. In Eight.ly OS, open **Environments → Add Agent**. It gives you one command that already holds the server address, the shared secret and a one-time enrollment token.
2. Run that command on the Docker host.
3. The host appears in Eight.ly OS as online. Pick it from the environment list and work with its containers.

The full walkthrough, with what each part of the command does, is in [Connect to Eight.ly OS](https://wiki.eight.ly/guides/agent/installation/#connect-to-eightly-os).

### Who connects to whom

Both sides open a connection, so both directions must be open:

```mermaid
sequenceDiagram
    participant H as Docker host (agent)
    participant O as Eight.ly OS
    H->>O: Outbound HTTPS to the dashboard: enrol once, then a heartbeat every 30 s
    O->>H: Inbound HTTPS to port 9001: containers, consoles, files
```

- **The host must reach the Eight.ly OS dashboard** over HTTPS, at the address in the install command. This is how the host enrols and stays marked online.
- **Eight.ly OS must reach the host on TCP port 9001** (change it with `--port`). Every container, console and file request travels this way.
- If the host has more than one address, set `--advertise-ip` to the one Eight.ly OS should use.

A host that stays offline almost always has one of these two paths blocked. Keep port 9001 on your home network or a VPN; see [What it will not do](#what-it-will-not-do).

### Requirements

Docker running on the host: Docker Engine on Linux, Docker Desktop on macOS and Windows. The agent talks to `/var/run/docker.sock` on Linux and macOS and to the named pipe `//./pipe/docker_engine` on Windows, unless you point it elsewhere with `--socket`. Rootless Docker and Podman have not been tested. The [file browser](https://wiki.eight.ly/guides/agent/file-browser/) needs to see Docker's volumes folder; Docker Desktop keeps it inside a virtual machine, so there the browser stays off unless `--volumes-path` points at the folder.

## Install

The command from Eight.ly OS runs the container image. Every other way to install:

| | Platform | |
|:--|:--|:--|
| **Container** | Linux | `ghcr.io/imogenlabs/eightly-agent` · [Docker](https://wiki.eight.ly/guides/agent/installation/#docker) · [Compose](https://wiki.eight.ly/guides/agent/installation/#docker-compose-recommended) |
| **Homebrew** | macOS, Linux | [Guide](https://wiki.eight.ly/guides/agent/installation/#homebrew-macos-linux) |
| **Scoop** | Windows | [Guide](https://wiki.eight.ly/guides/agent/installation/#scoop-windows) |
| **Packages** | Debian, Ubuntu, RHEL, Fedora | `.deb` and `.rpm` on [Releases](https://github.com/imogenlabs/eightly-agent/releases/latest), with a hardened [systemd unit](https://wiki.eight.ly/guides/agent/installation/#systemd-service) |
| **Windows service** | Windows | `.exe` on [Releases](https://github.com/imogenlabs/eightly-agent/releases/latest) · [guide](https://wiki.eight.ly/guides/agent/installation/#windows-service) |
| **Binary** | Linux (amd64, arm64, arm v7), macOS (Intel, Apple silicon), Windows (amd64) | On [Releases](https://github.com/imogenlabs/eightly-agent/releases/latest) · [guide](https://wiki.eight.ly/guides/agent/installation/#binary-download) |

Homebrew:

```bash
brew install imogenlabs/tap/eightly-agent
```

Scoop:

```powershell
scoop bucket add eightly https://github.com/imogenlabs/scoop-eightly
scoop install eightly-agent
```

Images are built for amd64, arm64 and arm v7. Before updating, read [Upgrading](https://wiki.eight.ly/guides/agent/upgrading/). To remove the agent, see [Uninstall](https://wiki.eight.ly/guides/agent/installation/#uninstall).

## What it does

| | |
|:--|:--|
| **Containers** | Start and stop containers; create and remove containers, images, networks and volumes through a checked [Docker API proxy](https://wiki.eight.ly/guides/agent/api-reference/) |
| **Console** | Attach to a container or open a shell in it over a [WebSocket console](https://wiki.eight.ly/guides/agent/websocket-console/) |
| **Files** | List, upload, download, rename and delete files in Docker volumes with the [file browser](https://wiki.eight.ly/guides/agent/file-browser/) |
| **Stays connected** | [Registers](https://wiki.eight.ly/guides/agent/registration-and-heartbeat/) with a one-time token, then sends a heartbeat every 30 seconds |
| **Metrics** | Optional Prometheus endpoint, off by default ([configuration](https://wiki.eight.ly/guides/agent/configuration/)) |

<table>
<tr>
<td width="50%"><img src="docs/images/agent-containers-local.webp" alt="Containers on the Eight.ly OS box" width="100%" /><p align="center"><sub>Containers on the box</sub></p></td>
<td width="50%"><img src="docs/images/agent-containers-remote.webp" alt="Containers on a remote host through the agent" width="100%" /><p align="center"><sub>The same screen for a remote host</sub></p></td>
</tr>
</table>

## What it will not do

The agent sits in front of the Docker socket, so it is built to refuse what would hand over the host:

- **Signed requests only.** Every protected call needs a token signed with the shared secret that names this agent and expires within 30 days. Only the health and version probes are open. [Authentication](https://wiki.eight.ly/guides/agent/authentication/)
- **An allow-list, not a pass-through.** Only listed Docker endpoints are forwarded. A container cannot be created with privileged mode, host namespaces, host devices or extra capabilities. [Allowed endpoints](https://wiki.eight.ly/guides/agent/api-reference/#allowed-docker-endpoints)
- **Host folders are opt-in.** Containers use named volumes until you name the host folders they may bind with `--allowed-bind-roots`. [Configuration](https://wiki.eight.ly/guides/agent/configuration/)
- **Encrypted, and pinned.** The agent serves TLS and pins the Eight.ly OS server's key the first time it connects. [TLS](https://wiki.eight.ly/guides/agent/tls/)
- **It protects itself.** Its own container cannot be stopped, restarted or removed through it. Its state and key cannot be mounted or read through it.

Keep port 9001 on a private network or VPN, never on the public internet. The full trust model, and what to do if the secret leaks, is in the [security model](https://wiki.eight.ly/guides/agent/security-model/). To report a vulnerability, see [SECURITY.md](SECURITY.md).

## Reference

| | |
|:--|:--|
| [Configuration](https://wiki.eight.ly/guides/agent/configuration/) | Every flag and environment variable, with defaults |
| [API reference](https://wiki.eight.ly/guides/agent/api-reference/) | Endpoints, the Docker allow-list, error answers |
| [Architecture](https://wiki.eight.ly/guides/agent/architecture/) | How a request travels from Eight.ly OS to the Docker socket |
| [Verifying releases](https://wiki.eight.ly/guides/agent/verifying-releases/) | Checksums, signatures, build provenance and the SBOM |
| [Troubleshooting](https://wiki.eight.ly/guides/agent/troubleshooting/) | Symptoms, causes and fixes |
| [Changelog](CHANGELOG.md) | What changed in each release |

## Build from source

```bash
git clone https://github.com/imogenlabs/eightly-agent.git
cd eightly-agent
make build        # the binary lands in build/eightly-agent
```

Go 1.26.4 or newer. Targets, cross-compiling and the test suites are in [Build from source](https://wiki.eight.ly/guides/agent/installation/#build-from-source) and [Development](https://wiki.eight.ly/guides/agent/development/).

## Contributing

Pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first, and please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[Apache License 2.0](LICENSE). The agent stays Apache 2.0; that will not change.

<div align="center"><sub>Built by <a href="https://imogenlabs.ai">Imogen Labs</a> for <a href="https://eight.ly">Eight.ly OS</a></sub></div>
