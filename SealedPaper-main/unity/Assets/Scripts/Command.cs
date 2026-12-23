using System.Collections.Generic;
using System.Threading;
using UnityEngine;

namespace SealedPaper {
    public class Command : MonoBehaviour {
        static readonly string[] Rooms = { "entrance", "checkpoint", "administration", "storage",
            "printing", "hall_a", "hall_b", "control" };
        readonly Dictionary<string, Renderer> rooms = new Dictionary<string, Renderer>();
        Store store = new Store();
        CancellationTokenSource stop;
        Camera cam;
        string api = "http://localhost:8000", socket = "ws://localhost:8000/ws", token = "",
            link = "offline", note = "", room, centre;
        bool test;
        Investigation[] cases = new Investigation[0];
        Findings findings;
        Vector2 left, right;

        [RuntimeInitializeOnLoadMethod]
        static void Boot() => new GameObject("Command").AddComponent<Command>();

        void Start() {
            api = PlayerPrefs.GetString("api", api);
            socket = PlayerPrefs.GetString("socket", socket);
            cam = Camera.main ? Camera.main : new GameObject("Camera").AddComponent<Camera>();
            new GameObject("Sun").AddComponent<Light>().type = LightType.Directional;
            FindObjectOfType<Light>().transform.rotation = Quaternion.Euler(50, -30, 0);
            Box("ground", new Vector3(0, -.6f, 0), new Vector3(60, 1, 45), new Color(.2f, .3f, .2f));
            foreach (var x in new[] { -22f, 22f }) Box("wall", new Vector3(x, 1, 0), new Vector3(.5f, 2, 30), Color.gray);
            Box("wall", new Vector3(0, 1, 15), new Vector3(44, 2, .5f), Color.gray);
            for (int i = 0; i < Rooms.Length; i++) {
                var p = new Vector3(-15 + (i % 4) * 10, 0, i < 4 ? -6 : 6);
                rooms[Rooms[i]] = Box(Rooms[i], p + Vector3.up * .1f, new Vector3(8, .2f, 8), Color.white);
                Box("desk", p + new Vector3(-2, .7f, 1), new Vector3(2, 1, 1), new Color(.45f, .3f, .2f));
                Box("back", p + new Vector3(0, 1.2f, 4), new Vector3(8, 2.4f, .2f), new Color(.8f, .8f, .75f));
            }
            Overview();
        }

        Renderer Box(string id, Vector3 pos, Vector3 size, Color colour) {
            var g = GameObject.CreatePrimitive(PrimitiveType.Cube);
            g.name = id; g.transform.position = pos; g.transform.localScale = size;
            var r = g.GetComponent<Renderer>(); r.material.color = colour;
            return r;
        }

        void Overview() {
            room = null;
            cam.transform.position = new Vector3(0, 30, -32);
            cam.transform.LookAt(Vector3.zero);
        }

        void Disconnect() { stop?.Cancel(); stop = null; link = "offline"; }

        async void Connect() {
            Disconnect(); Reset(false);
            PlayerPrefs.SetString("api", api); PlayerPrefs.SetString("socket", socket);
            var mine = stop = new CancellationTokenSource();
            await Net.Listen(socket, token, m => { if (stop == mine) store.Apply(m); },
                s => { if (stop == mine) link = s; }, mine.Token);
        }

        void Reset(bool testMode) {
            test = testMode; store = new Store(); centre = null; findings = null;
            cases = new Investigation[0]; note = "";
        }

        void OnDestroy() => Disconnect();

        void Update() {
            var t = cam.transform;
            if (GUIUtility.keyboardControl == 0)
                t.position += Quaternion.Euler(0, t.eulerAngles.y, 0) *
                    new Vector3(Input.GetAxis("Horizontal"), 0, Input.GetAxis("Vertical")) * 15 * Time.deltaTime;
            float s = Screen.height / 800f, x = Input.mousePosition.x / s;
            bool inScene = x > 290 && x < Screen.width / s - 330;
            if (inScene) t.position += t.forward * Input.mouseScrollDelta.y * 2;
            if (Input.GetMouseButton(1)) {
                t.Rotate(Vector3.up, Input.GetAxis("Mouse X") * 3, Space.World);
                t.Rotate(Vector3.right, -Input.GetAxis("Mouse Y") * 3);
            }
            if (inScene && Input.GetMouseButtonDown(0) && Physics.Raycast(cam.ScreenPointToRay(Input.mousePosition), out var hit)
                && rooms.ContainsKey(hit.collider.name)) room = hit.collider.name;

            var alerted = new HashSet<string>();
            foreach (var a in store.alerts) if (a.centre_id == centre && a.room != null) alerted.Add(a.room);
            foreach (var r in rooms)
                r.Value.material.color = alerted.Contains(r.Key) ? Color.red : r.Key == room ? Color.cyan : Color.white;
        }

        void Get(string path, System.Action<string> ok) {
            var from = store;
            Net.Send("GET", api + path, token, (code, body) => {
                if (from != store) return;
                if (code == 200) ok(body); else note = "Request failed: HTTP " + code;
            });
        }

        void OnGUI() {
            float s = Screen.height / 800f, w = Screen.width / s;
            GUI.matrix = Matrix4x4.Scale(new Vector3(s, s, 1));
            GUI.skin.label.wordWrap = true;

            GUILayout.BeginArea(new Rect(0, 0, 290, 800), GUI.skin.box);
            left = GUILayout.BeginScrollView(left);
            GUILayout.Label(test ? "TEST MODE: SIMULATED DATA" : "Connection: " + link);
            GUILayout.Label("API URL"); api = GUILayout.TextField(api);
            GUILayout.Label("WebSocket URL"); socket = GUILayout.TextField(socket);
            GUILayout.Label("Access token"); token = GUILayout.PasswordField(token, '*');
            if (GUILayout.Button("Connect")) Connect();
            if (GUILayout.Button("Test mode (simulated events)")) {
                Disconnect(); Reset(true);
                store.Apply("{\"type\":\"distribution.updated\",\"centre_id\":\"SIM-1\",\"status\":\"SIMULATED sent\"}");
                store.Apply("{\"type\":\"alert.access\",\"centre_id\":\"SIM-1\",\"room\":\"storage\",\"message\":\"SIMULATED sensor input\"}");
                centre = "SIM-1";
            }
            if (GUILayout.Button("Overview camera")) Overview();
            GUILayout.Label("Centres");
            foreach (var c in store.centres.Values) if (GUILayout.Button(c.id + " " + c.name)) centre = c.id;
            if (centre != null && store.centres.TryGetValue(centre, out var sel)) {
                GUILayout.Label($"Centre: {sel.name} ({sel.id})\nExam: {sel.examId}\nLast security event: {sel.lastSecurity}");
                foreach (var stage in Store.Stages) GUILayout.Label($"{stage}: {sel.Status(stage)}");
                if (sel.stages.TryGetValue("blockchain", out var b))
                    GUILayout.Label($"Network: {b.network}\nContract: {b.contract_status}\nTx: {b.tx_hash}\nBlock: {b.block_number}");
            }
            GUILayout.Label(room == null ? "Click a room for its alerts" : "Room: " + room);
            if (room != null) foreach (var a in store.alerts)
                if (a.centre_id == centre && a.room == room) GUILayout.Label(a.timestamp + " " + a.message);
            GUILayout.EndScrollView(); GUILayout.EndArea();

            GUILayout.BeginArea(new Rect(w - 330, 0, 330, 800), GUI.skin.box);
            right = GUILayout.BeginScrollView(right);
            GUILayout.Label(note);
            GUILayout.Label("Security alerts");
            foreach (var a in store.alerts) {
                if (!GUILayout.Button($"{a.timestamp} {a.type} {a.centre_id}")) continue;
                centre = a.centre_id; room = a.room; note = $"{a.severity} {a.message}";
            }
            var chosen = store.alerts.Find(a => a.centre_id == centre && a.room == room);
            if (!test && chosen?.event_id != null && GUILayout.Button("Acknowledge selected alert"))
                Net.Send("POST", $"{api}/security/events/{System.Uri.EscapeDataString(chosen.event_id)}/ack", token,
                    (code, _) => note = code >= 200 && code < 300 ? "Acknowledged" : "Not acknowledged: HTTP " + code);
            if (!test && GUILayout.Button("Load investigations"))
                Get("/forensics/investigations?limit=20", body =>
                    cases = JsonUtility.FromJson<InvestigationList>("{\"items\":" + body + "}").items);
            foreach (var i in cases)
                if (GUILayout.Button($"{i.investigation_id}\n{i.analysis_status} {i.outcome}")) {
                    findings = null;
                    note = $"Investigation: {i.investigation_id}\nEvidence: {i.evidence_id}";
                    if (i.analysis_status == "COMPLETED")
                        Get($"/forensics/investigations/{i.investigation_id}/findings", body => {
                            findings = JsonUtility.FromJson<Findings>(body);
                            var found = findings.SupportedCentre();
                            centre = found; room = null;
                            if (found != null && !store.centres.ContainsKey(found)) store.centres[found] = new Centre { id = found };
                        });
                }
            if (findings != null) {
                GUILayout.Label($"Outcome: {findings.assessment.outcome}\nScore: {findings.assessment.score}/100 (not a probability)\nCentre: {findings.SupportedCentre() ?? "not attributed"}");
                foreach (var m in findings.matches) GUILayout.Label("Fingerprint: " + m.fingerprint_id);
                foreach (var c in findings.checks) GUILayout.Label($"Integrity {c.name}: {(c.performed ? (string.IsNullOrEmpty(c.flag) ? "no flag" : c.flag) : "not performed")}");
                foreach (var c in findings.blockchain) GUILayout.Label($"{c.record_type}: {c.status}\n{c.tx_hash} block {c.block_number}");
            }
            GUILayout.Label("Live event feed");
            foreach (var e in store.feed) GUILayout.Label($"{e.timestamp} {e.type} {e.centre_id} {e.status}");
            GUILayout.EndScrollView(); GUILayout.EndArea();

            foreach (var r in rooms) {
                var p = cam.WorldToScreenPoint(r.Value.transform.position + Vector3.up * 2);
                float x = p.x / s;
                if (p.z > 0 && x > 340 && x < w - 380) GUI.Box(new Rect(x - 50, (Screen.height - p.y) / s, 100, 22), r.Key);
            }
        }
    }
}
