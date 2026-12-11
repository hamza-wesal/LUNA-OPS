import { useState } from "react";
import "./home.css";

const PATHS: [string, string, string, [string, string][]][] = [
  ["What's happening today", "Next launches, spaceflight news, who is in space, solar weather.", "#/live",
    [["Live feed", "#/live"], ["What is orbiting Earth", "#/earth"]]],
  ["Build and fly something", "Design a rocket, then follow a simulated mission to the lunar south pole.", "#/rocket",
    [["Rocket design lab", "#/rocket"], ["Play a whole mission", "#/mission"], ["Drive a rover", "#/rover"]]],
  ["Find a career or course", "Free courses, open data, jobs, and space organisations around the world.", "#/directory",
    [["Space directory", "#/directory"]]],
  ["Check our facts", "Where the numbers come from, what has been verified and what has not.", "#/methods",
    [["Data and methods", "#/methods"], ["Experiment results", "#/analytics"]]],
];

// Answers can be found in the Moon Atlas.
const CHALLENGES: { q: string; answers: string[]; hint: string; why: string }[] = [
  { q: "In what year did a spacecraft first make a soft landing on the Moon?", answers: ["1966"], hint: "Search the atlas for Luna 9.", why: "Luna 9 landed in February 1966." },
  { q: "How many Apollo missions landed people on the Moon?", answers: ["6", "six"], hint: "Filter the atlas by type: crewed landing.", why: "Apollo 11, 12, 14, 15, 16 and 17. Apollo 13 had to turn back." },
  { q: "Which Chang'e mission (number) first brought samples back from the far side?", answers: ["6", "chang'e 6", "change 6", "chang'e-6"], hint: "Filter by China and look at 2024.", why: "Chang'e 6, in June 2024." },
  { q: "In what year did people last walk on the Moon?", answers: ["1972"], hint: "Try the “Last crew” button above the globe.", why: "Apollo 17, December 1972." },
];

function Challenge({ c }: { c: (typeof CHALLENGES)[number] }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<boolean>();
  return (
    <li>
      <form onSubmit={(e) => { e.preventDefault(); setResult(c.answers.includes(text.trim().toLowerCase().replace(/’/g, "'"))); }}>
        <label>{c.q}
          <span><input value={text} onChange={(e) => { setText(e.target.value); setResult(undefined); }} aria-label={c.q} /><button disabled={!text.trim()}>Check</button></span>
        </label>
      </form>
      <p role="status" className={result ? "ok" : "muted"}>{result === undefined ? "" : result ? `Correct. ${c.why}` : `Not yet. ${c.hint}`}</p>
    </li>
  );
}

export default function Home() {
  return (
    <div className="home">
      <a className="home-flag" href="#/moon">
        <div>
          <small>Start here</small>
          <h2>Moon Atlas</h2>
          <p>Every landing, impact, orbiter and rover since 1959 on a globe you can zoom into, each with its source and a label showing how far we have checked it.</p>
          <span className="home-go">Explore the Moon →</span>
        </div>
        <i aria-hidden="true" />
      </a>
      <h3>Or pick what you came for</h3>
      <div className="home-paths">
        {PATHS.map(([title, text, main, links]) => (
          <section key={title}>
            <h4><a href={main}>{title}</a></h4><p>{text}</p>
            <div>{links.map(([l, h]) => <a key={h} href={h}>{l} →</a>)}</div>
          </section>))}
      </div>
      <h3>Try a challenge</h3>
      <ol className="home-quiz">{CHALLENGES.map((c) => <Challenge key={c.q} c={c} />)}</ol>
      <h3>Help real research</h3>
      <ul>
        <li><a href="https://science.nasa.gov/citizen-science/" target="_blank" rel="noopener noreferrer">NASA citizen science projects</a>: volunteer to classify and measure real mission data.</li>
        <li><a href="https://www.zooniverse.org/projects?discipline=astronomy" target="_blank" rel="noopener noreferrer">Zooniverse astronomy projects</a>: start in a browser, no training needed.</li>
      </ul>
    </div>
  );
}
