{{- define "platform.name" -}}
docproc
{{- end -}}

{{- define "platform.labels" -}}
app.kubernetes.io/name: {{ include "platform.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: kubernetes-production-platform
{{- end -}}

{{- define "platform.api.labels" -}}
{{ include "platform.labels" . }}
app.kubernetes.io/component: api
{{- end -}}

{{- define "platform.worker.labels" -}}
{{ include "platform.labels" . }}
app.kubernetes.io/component: worker
{{- end -}}

{{- define "platform.postgres.labels" -}}
{{ include "platform.labels" . }}
app.kubernetes.io/component: postgres
{{- end -}}

{{- define "platform.redis.labels" -}}
{{ include "platform.labels" . }}
app.kubernetes.io/component: redis
{{- end -}}
