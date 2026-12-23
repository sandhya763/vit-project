using System;
using System.Collections.Generic;
using UnityEngine;

namespace SealedPaper {
    [Serializable] public class Evt {
        public string type, event_id, centre_id, centre_name, exam_id, room, status, timestamp,
            severity, message, network, contract_status, tx_hash;
        public long block_number;
    }
    public class Centre {
        public string id, name, examId, lastSecurity;
        public readonly Dictionary<string, Evt> stages = new Dictionary<string, Evt>();
        public string Status(string stage) => stages.TryGetValue(stage, out var e) ? e.status : "not reported";
    }
    public class Store {
        public static readonly string[] Stages = { "generation", "encryption", "release", "fingerprint",
            "distribution", "receipt", "access", "investigation", "blockchain" };
        public readonly Dictionary<string, Centre> centres = new Dictionary<string, Centre>();
        public readonly List<Evt> feed = new List<Evt>(), alerts = new List<Evt>();
        readonly HashSet<string> seen = new HashSet<string>();

        public bool Apply(string json) {
            Evt e;
            try { e = JsonUtility.FromJson<Evt>(json); } catch (ArgumentException) { return false; }
            if (e == null || string.IsNullOrEmpty(e.type)) return false;
            if (!string.IsNullOrEmpty(e.event_id) && !seen.Add(e.event_id)) return false;
            feed.Insert(0, e);
            if (feed.Count > 100) feed.RemoveAt(100);
            bool alert = e.type.StartsWith("alert.");
            if (alert) alerts.Insert(0, e);
            if (string.IsNullOrEmpty(e.centre_id)) return true;
            if (!centres.TryGetValue(e.centre_id, out var c)) centres[e.centre_id] = c = new Centre { id = e.centre_id };
            if (!string.IsNullOrEmpty(e.centre_name)) c.name = e.centre_name;
            if (!string.IsNullOrEmpty(e.exam_id)) c.examId = e.exam_id;
            if (alert) c.lastSecurity = e.timestamp + " " + e.message;
            var stage = e.type.Split('.')[0];
            if (Array.IndexOf(Stages, stage) >= 0) c.stages[stage] = e;
            return true;
        }
    }
    [Serializable] public class Investigation { public string investigation_id, evidence_id, analysis_status, outcome; }
    [Serializable] public class InvestigationList { public Investigation[] items; }
    [Serializable] public class Assessment { public string outcome; public float score; }
    [Serializable] public class Match { public string fingerprint_id, centre_id; }
    [Serializable] public class Check { public string name, flag; public bool performed; }
    [Serializable] public class Chain { public string record_type, status, tx_hash; public long block_number; }
    [Serializable] public class Findings {
        public Assessment assessment; public Match[] matches; public Check[] checks; public Chain[] blockchain;
        public string SupportedCentre() {
            var o = assessment?.outcome;
            if (o != "Confirmed fingerprint match" && o != "Probable match") return null;
            return matches != null && matches.Length > 0 ? matches[0].centre_id : null;
        }
    }
}
