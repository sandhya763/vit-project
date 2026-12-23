using System;
using System.IO;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Networking;

namespace SealedPaper {
    public static class Net {
        [Serializable] class Auth { public string type = "auth", token; }
        public static int Delay(int attempt) => Math.Min(30, 1 << Math.Min(attempt, 5));

        public static async Task Listen(string url, string token, Action<string> message, Action<string> status, CancellationToken stop) {
            int attempt = 0;
            var buffer = new byte[8192];
            while (!stop.IsCancellationRequested) {
                try {
                    using (var ws = new ClientWebSocket()) {
                        status("connecting");
                        await ws.ConnectAsync(new Uri(url), stop);
                        var auth = Encoding.UTF8.GetBytes(JsonUtility.ToJson(new Auth { token = token }));
                        await ws.SendAsync(new ArraySegment<byte>(auth), WebSocketMessageType.Text, true, stop);
                        status("connected"); attempt = 0;
                        var data = new MemoryStream();
                        while (ws.State == WebSocketState.Open) {
                            var r = await ws.ReceiveAsync(new ArraySegment<byte>(buffer), stop);
                            if (r.MessageType == WebSocketMessageType.Close) break;
                            data.Write(buffer, 0, r.Count);
                            if (data.Length > 1000000) break;
                            if (!r.EndOfMessage) continue;
                            message(Encoding.UTF8.GetString(data.ToArray()));
                            data.SetLength(0);
                        }
                    }
                } catch (Exception e) { if (!stop.IsCancellationRequested) Debug.LogWarning("WebSocket: " + e.Message); }
                if (stop.IsCancellationRequested) break;
                status("disconnected, retrying");
                try { await Task.Delay(Delay(attempt++) * 1000, stop); } catch (OperationCanceledException) { }
            }
        }

        public static void Send(string method, string url, string token, Action<long, string> done) {
            var req = new UnityWebRequest(url, method) { downloadHandler = new DownloadHandlerBuffer(), timeout = 20 };
            req.SetRequestHeader("Authorization", "Bearer " + token);
            req.SendWebRequest().completed += _ => { done(req.responseCode, req.downloadHandler.text); req.Dispose(); };
        }
    }
}
