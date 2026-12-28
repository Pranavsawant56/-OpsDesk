{{- define "opsdesk.name" -}}
{{ .Chart.Name }}
{{- end -}}


{{- define "opsdesk.fullname" -}}
{{ .Release.Name | trunc 48 | trimSuffix "-" }}
{{- end -}}


{{- define "opsdesk.selectorLabels" -}}
app.kubernetes.io/name: {{ include "opsdesk.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}


{{- define "opsdesk.labels" -}}
{{ include "opsdesk.selectorLabels" . }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}