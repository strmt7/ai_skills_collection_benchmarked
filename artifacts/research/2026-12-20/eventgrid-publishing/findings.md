# Event Grid Python publishing review

Compared both locked resources with the Microsoft skills archive at
`a2c05249c4a20103dd954ca702467aa328aac031`. The preserved original retains whitespace
normalized in the mirror. The acceptance examples repeat two integration
problems observed with azure-eventgrid 4.22.1 and azure-core 1.41.0.

- Importing CloudEvent from azure.eventgrid raised ImportError. The core
  messaging model serialized successfully on both publishing paths.
- Supplying namespace_topic at send time on a publisher created without it
  raised TypeError in Session.request. Setting it on the constructor produced
  a POST to /topics/orders:publish. The custom topic used /api/events.

The synchronous controls intercepted prepared HTTP requests. They checked
stable event identities across attempts, separate sources sharing an ID,
a rejected batch and validation before transmission. No live delivery,
async transport or model improvement was evaluated.
