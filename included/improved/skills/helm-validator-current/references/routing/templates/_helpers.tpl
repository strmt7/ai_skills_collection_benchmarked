{{- define "routing.selector" -}}
app.kubernetes.io/name: routing
app.kubernetes.io/instance: {{ .Release.Name | quote }}
{{- end -}}
