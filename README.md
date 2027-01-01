<p align="center"><img src="apps/web/public/reference/mark.svg" alt="Niroo" width="64" height="64"></p>

<h1 align="center">Niroo</h1>

<p align="center"><strong>Know what a new role will cost before you post it</strong></p>

Niroo helps a hiring manager turn a staffing request into a headcount plan. Compare monthly costs, check the assumptions with finance and use the approved brief to draft a job ad that explains the work.

<p align="center">
<a href="docs/guide/en/features.md"><img src="docs/guide/badges/features.svg" alt="16 Guides" height="28"></a>
<a href="docs/guide/en/interfaces.md#http-operations"><img src="docs/guide/badges/interfaces.svg" alt="138 API" height="28"></a>
<a href="docs/guide/en/agents.md#registered-workflows"><img src="docs/guide/badges/agents.svg" alt="3 Workflows" height="28"></a>
<a href="docs/guide/en/interfaces.md#mcp-tools"><img src="docs/guide/badges/tools.svg" alt="58 MCP tools" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-kubernetes"><img src="docs/guide/badges/kubernetes.svg" alt="6 Workloads" height="28"></a>
</p>

<p align="center">
<a href="DEVELOPMENT.md"><img src="docs/guide/badges/python.svg" alt="Python" height="28"></a>
<a href="docs/guide/en/interfaces.md"><img src="docs/guide/badges/fastapi.svg" alt="FastAPI" height="28"></a>
<a href="docs/architecture/system.json"><img src="docs/guide/badges/postgres.svg" alt="PostgreSQL" height="28"></a>
<a href="docs/guide/en/index.md"><img src="docs/guide/badges/web.svg" alt="Next.js" height="28"></a>
</p>

<p align="center">
<a href="docs/guide/en/index.md">Start here</a> · <a href="docs/guide/en/features.md">Features</a> · <a href="docs/guide/en/agents.md">AI agents</a> · <a href="docs/guide/en/deployment.md#deploy-kubernetes">Kubernetes</a> · <a href="docs/guide/en/deployment.md#deploy-infrastructure">OpenTofu &amp; Terraform</a> · <a href="docs/guide/en/interfaces.md">API and MCP</a> · <a href="docs/explore.html">Interactive manual (open from checkout)</a>
</p>

<p align="center">
<a href="docs/guide/en/features.md">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/journey.png">
  <img src="docs/images/journey.gif" alt="Niroo workflow. Describe a new hire → Estimate monthly hiring costs → Rewrite and publish an ad" width="100%">
</picture>
</a>
</p>

**1** [Describe a new hire](docs/guide/en/features.md#topic-new-hire) · **2** [Estimate monthly hiring costs](docs/guide/en/features.md#topic-vacancy-budget) · **3** [Rewrite and publish an ad](docs/guide/en/features.md#topic-ad-versions)

### Inside Niroo

Turn a staffing need into a hiring plan you can afford. Hiring for small businesses — an agent writes the ad, sources, screens and shortlists over messengers.

[![Niroo home in dark mode](docs/images/resana-dark.png)](docs/guide/en/index.md)

## Start with a real task

### Staff the morning shift in three weeks

A café needs a morning supervisor in three weeks. Enter the hours and headcount, compare the project budget with the available allowance, then review the advertisement before choosing a channel.

**[Filter three active hiring projects that are still collecting candidates.](docs/guide/en/features.md#topic-hires-list)**

![Filter three active hiring projects that are still collecting candidates.](docs/images/workspace.png)

### Follow the workflow

<p align="center"><img src="docs/guide/figures/guide-new-hire.svg" alt="Describe a new hire" width="624"></p>

| Step | Guide | How to check your work |
| --- | --- | --- |
| 1 | [Describe a new hire](docs/guide/en/features.md#topic-new-hire) | Reopen the project in Hires and confirm the role and team size. |
| 2 | [Estimate monthly hiring costs](docs/guide/en/features.md#topic-vacancy-budget) | Compare the monthly estimate with the budget you plan to submit for review. |
| 3 | [Rewrite and publish an ad](docs/guide/en/features.md#topic-ad-versions) | Review the new version, then check delivery separately for each channel. |

**[Check the stage and match strength of applicants for the Barista role.](docs/guide/en/features.md#topic-candidate-decisions)**

![Check the stage and match strength of applicants for the Barista role.](docs/images/workflow.png)

> [!TIP]
> **The project shows the expected time and allowance.** Separate a new project from an extension. The extension adds time to the selected active project and preserves existing usage. Check the receipt before attempting another payment.

Free covers one 30-day project. A 60-day project costs 14,900,000 IRR. A 30-day extension costs 7,450,000 IRR. Plus costs 34,900,000 IRR per 30-day term with up to three concurrent projects. A project purchase and a subscription have different receipts.

**[Review the four-person shortlist and compare the top three before choosing whom to interview.](docs/guide/en/features.md#topic-shortlist)**

![Review the four-person shortlist and compare the top three before choosing whom to interview.](docs/images/detail.png)

### Write one role for several channels

Check the proposed wording against the hours and requirements agreed with the hiring manager. Switch channels to see which details fit in each version. Resolve missing facts before sharing the opening.

**[Check the Resana ad draft against the confirmed hours, location, benefits and requirements.](docs/guide/en/features.md#topic-ad-versions)**

![Check the Resana ad draft against the confirmed hours, location, benefits and requirements.](docs/images/page.png)

## AI agents and human review

<p>
<a href="docs/guide/en/agents.md"><img src="docs/guide/badges/copilot.svg" alt="AI assistant" height="28"></a>
<a href="docs/guide/en/agents.md#access-and-effects"><img src="docs/guide/badges/permissions.svg" alt="Permissions" height="28"></a>
</p>

Open Copilot in the relevant account. Try this request against a record you can inspect.

<p align="center"><img src="docs/guide/figures/ai.svg" alt="Request, assistant and review in Niroo" width="624"></p>

> [!NOTE]
> List my active hiring projects in Niroo. Show the expiry date, pending approval count and suggested next step for each. Flag any missing dates.

Choose **Review Niroo hires** in the workflow guide. The registered agent is `resana.hire_copilot`. This sequence uses registered tools. Treat a prepared post and a delivered post separately. Check the channel receipt. If no delivery is recorded, check authorization and the remaining project allowance before trying again.

<details>
<summary>Trace the agent’s tool calls</summary>

```mermaid
sequenceDiagram
    actor Person
    participant Run as Workflow
    participant P0 as Niroo
    Person->>Run: niroo_hires
    Note over Person,Run: Check account, permissions and inputs
    Run->>P0: list_hires
    P0-->>Run: Result or request for review
    Run-->>Person: Inspect the record and any outstanding decision
```

</details>

> [!IMPORTANT]
> Check the active account and workspace before confirming a proposal. If a tool stops at a permission or approval step, inspect the saved record before retrying.

[![The Niroo AI guide and example request](docs/images/assistant-guide.png)](docs/guide/en/agents.md)

> [!CAUTION]
> An extension can spend more of the project budget. Match the new end date to the existing project and check the remaining allowance before confirming.

**[Review a barista’s answers about shifts alongside a private team note.](docs/guide/en/features.md#topic-candidate-decisions)**

![Review a barista’s answers about shifts alongside a private team note.](docs/images/context.png)

## System design

Niroo keeps versions of the job ad, its budget and pending actions. A publication request can be waiting for a decision even after the assistant has finished. Compare a project with Fori staffing needs in Core. Use the Kadr export only after confirming the target opening and the candidates eligible for transfer.

[![Niroo system architecture, components and data flow](docs/images/system-design.png)](docs/images/system-design.svg)

Open the [architecture explorer](docs/architecture/explore.html) in your checkout. Select a service to follow the request, trace a Copilot review or change replica counts to see how Kubernetes resource requests change.

[Open the vector diagram](docs/images/system-design.svg) · [Diagram source](docs/architecture/system.py) · [Components and data paths](docs/architecture/system.json) · [Rendering instructions](docs/architecture/render.md)

<details>
<summary>Trace an individual request</summary>

```mermaid
flowchart LR
  U["Business owner"] --> W["Hiring project"]
  W --> P["Niroo API"]
  P --> C["Budget and remaining days"]
  C --> S[("An approved hiring plan")]
  U -. "Connected workflow" .-> A["Resana Copilot"]
  A --> G["Core identity and tool policy"]
  G --> P
  A -. "Optional inference" .-> M["Model router"]
  S --> V["Hiring plan"]
```

</details>

**138 documented HTTP operations** · **58 MCP tools** · **3 guided workflows** · **16 feature guides**

Use the [interface inventory](docs/guide/en/interfaces.md) to identify the operation and its product. The [interactive reference](apps/web/public/reference/index.html) includes the exported request and response definitions. A registered tool still needs the relevant user's access and an enabled product.

## Install with Docker

<p>
<a href="docs/guide/en/deployment.md#deploy-docker"><img src="docs/guide/badges/docker.svg" alt="Docker Compose" height="28"></a>
</p>

Run these commands in a checkout of this repository with Docker, Compose v2 and Make available. Use the development settings for a private trial. The Make target sets the environment and allows local codes. Keep outbound messaging, payment and model settings separate. Check the selected organization before creating a hire.

```bash
set -eu
test -f .env || cp .env.example .env
make up
```

Open [the development site](http://localhost:8080). Reserve the published host ports `8080` when running the complete development stack. Use the same Compose project when reading the logs.

```bash
docker compose ps
docker compose logs --tail=60 web api identity agent
```

[Deployment guide](docs/guide/en/deployment.md) · [First workflow](docs/guide/en/features.md) · [Developer setup](DEVELOPMENT.md)

## Kubernetes and Helm

<p>
<a href="docs/guide/en/deployment.md#deploy-kubernetes"><img src="docs/guide/badges/helm.svg" alt="Helm" height="28"></a>
</p>

<p align="center"><img src="docs/guide/figures/kubernetes.svg" alt="Niroo Helm chart and 6 workloads" width="624"></p>

The [niroo chart](deploy/helm/niroo/Chart.yaml) describes 6 application components. Inspect its [values](deploy/helm/niroo/values.yaml) and render a preview before selecting an environment.

```bash
set -eu
umask 077
chart=deploy/helm/niroo
helm lint "$chart"
preview=$(mktemp)
helm template niroo "$chart" --namespace resana > "$preview"
grep '^kind:' "$preview" | sort | uniq -c
printf 'Review %s locally\n' "$preview"
```

| Chart key | Enabled | Replicas | CPU request | Memory request | Autoscaling |
| --- | --- | --- | --- | --- | --- |
| `components.web` | Yes | 2 | 100m | 192Mi | HPA 2–10 |
| `components.api` | Yes | 2 | 250m | 256Mi | HPA 2–20 |
| `components.identity` | Yes | 2 | 100m | 192Mi | HPA 2–6 |
| `components.chat` | Yes | 2 | 150m | 192Mi | HPA 2–12 |
| `components.agent` | Yes | 2 | 250m | 256Mi | HPA 2–12 |
| `components.sourcing` | Yes | 2 | 200m | 384Mi | HPA 2–8 |

At the chart minimum, 12 application pods request 2.1 CPU cores and 2,944 MiB of RAM. [Compare replica counts](docs/explore.html?lang=en#kubernetes) in the downloaded guide and export the estimate as JSON.

The table shows requests per replica and the chart’s autoscaling range. A dash means the value is unspecified. KEDA workloads require its operator and event sources.

> [!WARNING]
> Allow capacity for data services, system pods and overlapping replicas during a rollout. Keep cluster credentials and production values out of the checkout.

Check identity and API readiness before opening chat. Verify an unpublished project survives reconnecting the web client. For delayed assistant replies compare the agent queue and model latency before changing the number of chat instances.

## Ansible release checks

<p>
<a href="docs/guide/en/deployment.md#deploy-ansible"><img src="docs/guide/badges/ansible.svg" alt="Ansible" height="28"></a>
</p>

Use [the release playbook](deploy/ansible/release.yml) from the product checkout. The initial check leaves the cluster unchanged. Prepare an absolute, private values file for your target environment.

```bash
python3.13 -m venv .release-venv
. .release-venv/bin/activate
python -m pip install ansible==13.8.0
ansible-galaxy collection list kubernetes.core
helm version --short
ansible-playbook -i localhost, deploy/ansible/release.yml --check
```

[Review values, rollout and recovery](docs/guide/en/deployment.md) before enabling an install. Choose a single owner for a release. Check the existing state before switching tools.

## OpenTofu, Terraform and GitOps

<p>
<a href="docs/guide/en/deployment.md#deploy-infrastructure"><img src="docs/guide/badges/tofu.svg" alt="OpenTofu" height="28"></a>
<a href="deploy/cloud/preview/main.tf"><img src="docs/guide/badges/terraform.svg" alt="Terraform" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-vagrant"><img src="docs/guide/badges/vagrant.svg" alt="Vagrant" height="28"></a>
<a href="docs/guide/en/deployment.md#deploy-flux"><img src="docs/guide/badges/flux.svg" alt="Flux GitOps" height="28"></a>
</p>

<p align="center"><img src="docs/guide/figures/infrastructure.svg" alt="OpenTofu, Helm and Terraform" width="624"></p>

Compare a local render of the niroo chart with the Helm provider. Install Python 3.10+, Helm 3 and one of the two supported engines. Pick one command and set the preview Kubernetes version to match your target.

```bash
python3 deploy/cloud/run.py preview tofu --kube-version 1.35.0
python3 deploy/cloud/run.py preview terraform --kube-version 1.35.0
```

The sample chart renders **63 Kubernetes objects** without test hooks. Open the [OpenTofu guide](docs/explore.html?lang=en&engine=tofu#infrastructure) or [Terraform guide](docs/explore.html?lang=en&engine=terraform#infrastructure) in the checkout to compare the JSON counts, then review the plan with the release owner.

| Path | What it does |
| --- | --- |
| [OpenTofu and Terraform](deploy/cloud/preview/main.tf) | Compare resources by kind with a provider plan. The preview has no writable release. |
| [Remote state](deploy/cloud/release/main.tf) | Prepare a separate stage, review the Kubernetes namespace and lock state before applying a plan. |
| [Vagrant lab](deploy/cloud/Vagrantfile) | Package the chart at HEAD. Compare both engines in an isolated Ubuntu or Debian guest. |
| [Flux GitOps](deploy/cloud/run.py) | Generate a suspended HelmRelease for a reviewed Git source and a namespace-scoped values Secret. |

### Verify a release from GitHub and GHCR

<p>
<a href="docs/releases.md"><img src="docs/guide/badges/ghcr.svg" alt="GHCR" height="28"></a>
<a href=".github/workflows/release.yml"><img src="docs/guide/badges/signatures.svg" alt="Signatures" height="28"></a>
</p>

[Download the release package](https://github.com/resana-ai/niroo/releases) · [Browse GitHub Packages](https://github.com/orgs/resana-ai/packages)

Before rolling out Niroo, match the signed container images to the Helm chart and Git commit. The [release guide](docs/releases.md) lists the image paths, checksums and verification commands.

[Follow the release, VM and GitOps instructions](docs/guide/en/deployment.md) · [Explore the interactive guide](docs/explore.html#infrastructure)

## Explore the guides

[![Niroo interactive manual in dark mode](docs/images/manual-dark.png)](docs/explore.html)

Open `docs/explore.html` from the checkout in your browser. Select a numbered part of the illustration, search for a feature with **Ctrl+K** and follow its links to the relevant API and agent tools. The Markdown editions work directly in the repository.

[English guides](docs/guide/en/index.md) · [Workflow steps](docs/guide/en/agents.md) · [API inventory](docs/guide/en/interfaces.md)

[Docker Compose](docs/guide/en/deployment.md#deploy-docker) · [Helm](docs/guide/en/deployment.md#deploy-kubernetes) · [Ansible](docs/guide/en/deployment.md#deploy-ansible) · [OpenTofu and Terraform](docs/guide/en/deployment.md#deploy-infrastructure) · [Vagrant](docs/guide/en/deployment.md#deploy-vagrant) · [Flux](docs/guide/en/deployment.md#deploy-flux)
