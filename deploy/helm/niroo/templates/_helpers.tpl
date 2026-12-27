{{- define "niroo.name" -}}
{{- .Chart.Name -}}
{{- end -}}

{{- define "niroo.fullname" -}}
{{- if contains .Chart.Name .Release.Name -}}
{{- .Release.Name | trunc 40 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name .Chart.Name | trunc 40 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "niroo.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
app.kubernetes.io/name: {{ include "niroo.name" . }}
app.kubernetes.io/instance: {{ .Release.Name | quote }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: resana
{{- end -}}

{{- define "niroo.selectorLabels" -}}
app.kubernetes.io/name: {{ include "niroo.name" . }}
app.kubernetes.io/instance: {{ .Release.Name | quote }}
{{- end -}}

{{- define "niroo.image" -}}
{{- $root := index . 0 -}}
{{- $name := index . 1 -}}
{{- $img := $root.Values.image -}}
{{- $pins := $img.digests | default dict -}}
{{- $repo := printf "%s/%s/%s" $img.registry $img.repository $name -}}
{{- if hasKey $pins $name -}}
  {{- $digest := index $pins $name -}}
  {{- if not (regexMatch "^sha256:[0-9a-f]{64}$" $digest) -}}
    {{- fail (printf "Invalid image.digests.%s, expected sha256 and 64 lowercase hex characters" $name) -}}
  {{- end -}}
  {{- printf "%s@%s" $repo $digest -}}
{{- else if $img.requireDigests -}}
  {{- fail (printf "Missing image.digests.%s" $name) -}}
{{- else -}}
  {{- printf "%s:%s" $repo ($img.tag | default $root.Chart.AppVersion) -}}
{{- end -}}
{{- end -}}

{{- define "niroo.component" -}}
{{- $root := index . 0 -}}
{{- $name := index . 1 -}}
{{- printf "%s-%s" (include "niroo.fullname" $root) $name -}}
{{- end -}}

{{- define "niroo.secretName" -}}
{{- printf "%s-secrets" (include "niroo.fullname" .) -}}
{{- end -}}

{{- define "niroo.pgCluster" -}}
{{- printf "%s-pg" (include "niroo.fullname" .) -}}
{{- end -}}

{{- define "niroo.pgHost" -}}
{{- if .Values.postgres.pooler.enabled -}}
{{- printf "%s-pooler" (include "niroo.pgCluster" .) -}}
{{- else -}}
{{- printf "%s-rw" (include "niroo.pgCluster" .) -}}
{{- end -}}
{{- end -}}

{{- define "niroo.podSecurity" -}}
runAsNonRoot: true
runAsUser: 10001
runAsGroup: 10001
fsGroup: 10001
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{- define "niroo.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
{{- end -}}

{{- define "niroo.databaseEnv" -}}
{{- $root := index . 0 -}}
{{- $name := index . 1 -}}
{{- $c := index . 2 -}}
{{- if $c.database }}
- name: NIROO_DB_USER
  valueFrom:
    secretKeyRef:
      name: {{ include "niroo.pgCluster" $root }}-app
      key: username
- name: NIROO_DB_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ include "niroo.pgCluster" $root }}-app
      key: password
- name: NIROO_{{ upper $name }}_DATABASE_URL
  value: postgresql+asyncpg://$(NIROO_DB_USER):$(NIROO_DB_PASSWORD)@{{ include "niroo.pgHost" $root }}:5432/{{ $c.database }}
{{- end }}
{{- end -}}
