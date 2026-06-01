import { useEffect, useState } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

export default function App() {
  const [health, setHealth] = useState("not checked");
  const [jobs, setJobs] = useState([]);
  const [name, setName] = useState("demo-job");
  const [prompt, setPrompt] = useState("Summarize Docker networking.");

  async function checkHealth() {
    if (!API_BASE_URL) {
      setHealth("VITE_API_BASE_URL is empty");
      return;
    }

    const res = await fetch(`${API_BASE_URL}/health`);
    setHealth(JSON.stringify(await res.json()));
  }

  async function loadJobs() {
    if (!API_BASE_URL) return;

    const res = await fetch(`${API_BASE_URL}/jobs`);
    setJobs(await res.json());
  }

  async function submitJob() {
    if (!API_BASE_URL) {
      alert("VITE_API_BASE_URL is empty");
      return;
    }

    await fetch(`${API_BASE_URL}/jobs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, prompt }),
    });

    await loadJobs();
  }

  useEffect(() => {
    checkHealth();
    loadJobs();
  }, []);

  return (
    <main style={{ fontFamily: "sans-serif", maxWidth: 900, margin: "40px auto" }}>
      <h1>LLM Job Dashboard</h1>
      <p>API base: {API_BASE_URL || "not configured"}</p>
      <p>Health: {health}</p>

      <input value={name} onChange={(event) => setName(event.target.value)} />
      <br />
      <textarea
        value={prompt}
        onChange={(event) => setPrompt(event.target.value)}
        rows={4}
        cols={80}
      />
      <br />
      <button onClick={submitJob}>Submit job</button>
      <button onClick={loadJobs}>Refresh jobs</button>

      <pre>{JSON.stringify(jobs, null, 2)}</pre>
    </main>
  );
}
