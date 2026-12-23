# SealedPaper Security Command (Unity 2022.3 LTS)

**Not yet opened or compiled in Unity, and the tests have not been run.**

## Run
Add the folder in Unity Hub, open it, and press Play in the default empty scene. The centre
is generated from code. Enter the API URL, WebSocket URL and access token, then Connect.
URLs are remembered; the token is never saved. Use https/wss outside local development.

Controls: WASD move, right-drag rotate, scroll zoom, click a room.

Tests: Window > General > Test Runner > EditMode.

Build: keep Project Settings > Player > Active Input Handling on "Input Manager", save the
empty scene, add it in File > Build Settings, choose Windows or Linux, then Build.
In a build, check that the default material renders. WebGL is not supported.

## WebSocket contract (ASSUMED: confirm with your backend)
The client first sends `{"type":"auth","token":"..."}`. Each message is one flat JSON event;
see `Docs/sample_events.jsonl`. `type` is `<stage>.<action>`, where stage is generation,
encryption, release, fingerprint, distribution, receipt, access, investigation or blockchain.
Alerts use `alert.<kind>`. `room` is one of entrance, checkpoint, administration, storage,
printing, hall_a, hall_b, control. The Account 10 module has no event publisher.

Acknowledgement (assumed): `POST /security/events/{event_id}/ack`.

Investigations use the Account 10 REST API: `/forensics/investigations` and `.../findings`.

## Not included
URP, scene/prefab/material assets, detailed models and signage, login screen (paste a token),
initial state loading over REST (status appears as events arrive), separate manager classes,
UI Toolkit/Canvas (IMGUI is used), and live connection and room selection tests.
