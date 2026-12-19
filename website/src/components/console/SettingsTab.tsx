"use client";
import { useEffect, useState } from "react";
import { api, type Settings } from "@/lib/api";
import { Btn, Field, inputCls, Panel, Seg, Toggle } from "./ui";

export default function SettingsTab() {
  const [s, setS] = useState<Settings | null>(null);
  const [recipients, setRecipients] = useState("");
  const [phones, setPhones] = useState("");
  const [tg, setTg] = useState("");
  const [hw, setHw] = useState("");
  const [saved, setSaved] = useState("");
  const [log, setLog] = useState<string[]>([]);
  const [busy, setBusy] = useState("");

  useEffect(() => {
    api.settings().then((x) => { setS(x); setRecipients(x.recipients.join("\n")); setPhones(x.sms_numbers.join("\n")); });
  }, []);
  if (!s) return <p className="micro">Loading settings…</p>;

  const set = <K extends keyof Settings>(k: K, v: Settings[K]) => setS({ ...s, [k]: v });
  const num = (k: keyof Settings) => (e: React.ChangeEvent<HTMLInputElement>) => set(k, Number(e.target.value) as never);

  const save = async () => {
    await api.saveSettings({
      ...s,
      recipients: recipients.split(/\s+/).filter((r) => r.includes("@")),
      sms_numbers: phones.split(/[\n,]+/).map((p) => p.trim()).filter((p) => p.replace(/\D/g, "").length >= 10),
    });
    setSaved("Saved - applies the next time you press Start / Analyse.");
    setTimeout(() => setSaved(""), 4000);
  };
  const findHardware = async () => {
    if (!s) return;
    setBusy("find");
    setHw("Scanning the network for the Sender NodeMCU…");
    try {
      const r = await api.findHardware();
      if (r.esp_ip) {
        setS({ ...s, esp_ip: r.esp_ip });
        setHw(`Found the Sender at ${r.esp_ip} - saved. Press "Test buzzer" to check.`);
      } else {
        setHw(`Not found on ${r.networks.map((n) => n + ".x").join(", ")}. Is the Sender powered and on the same Wi-Fi (or is the laptop on SENTINEL-ALERT)?`);
      }
    } catch (e) { setHw((e as Error).message); }
    finally { setBusy(""); }
  };
  const connectTelegram = async () => {
    if (!s) return;
    setBusy("tg");
    try {
      await api.saveSettings({ ...s, telegram_token: s.telegram_token });
      const r = await api.telegramConnect();
      setS({ ...s, telegram_token: "", has_telegram_token: true, telegram_chat_ids: r.chat_ids });
      setTg(r.chats.length
        ? `Connected to @${r.bot} - chats: ${r.chats.map((c) => c.name || c.id).join(", ")}`
        : `Bot @${r.bot} found. Open it in Telegram, press Start (or send "hi"), then click Connect again.`);
    } catch (e) { setTg((e as Error).message); }
    finally { setBusy(""); }
  };
  const test = async (ch: "email" | "telegram" | "sms" | "hardware" | "popup") => {
    setBusy(ch);
    try { const r = await api.testChannel(ch); setLog((l) => [...r.log, ...l].slice(0, 12)); }
    finally { setBusy(""); }
  };

  return (
    <div className="grid gap-5 xl:grid-cols-2">
      <Panel title="// Location & alert channels">
        <div className="space-y-4">
          <Field label="Camera location (written in every alert)">
            <input className={inputCls} value={s.camera_location} onChange={(e) => set("camera_location", e.target.value)} />
          </Field>
          <div className="flex flex-wrap gap-6">
            <Toggle checked={s.email_enabled} onChange={(v) => set("email_enabled", v)} label="E-mail" />
            <Toggle checked={s.hardware_enabled} onChange={(v) => set("hardware_enabled", v)} label="NodeMCU buzzer" />
            <Toggle checked={s.popup_enabled} onChange={(v) => set("popup_enabled", v)} label="Desktop popup" />
            <Toggle checked={s.telegram_enabled} onChange={(v) => set("telegram_enabled", v)} label="Telegram" />
            <Toggle checked={s.sms_enabled} onChange={(v) => set("sms_enabled", v)} label="SMS" />
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="Sender Gmail"><input className={inputCls} value={s.sender_email} onChange={(e) => set("sender_email", e.target.value)} /></Field>
            <Field label="Gmail app password" hint={s.has_password ? "Stored - leave empty to keep it" : "Not set"}>
              <input className={inputCls} type="password" value={s.sender_password} placeholder={s.has_password ? "••••••••" : ""} onChange={(e) => set("sender_password", e.target.value)} />
            </Field>
          </div>
          <Field label="Recipients (one per line)">
            <textarea className={`${inputCls} min-h-[84px]`} value={recipients} onChange={(e) => setRecipients(e.target.value)} />
          </Field>
          <Field label="NodeMCU IP" hint="Receives GET /alert?type=1 (fire) | 2 (ambulance) | 3 (police)">
            <div className="flex gap-2">
              <input className={inputCls} value={s.esp_ip} onChange={(e) => set("esp_ip", e.target.value)} />
              <Btn onClick={findHardware} disabled={!!busy}>{busy === "find" ? "Scanning…" : "Find NodeMCU"}</Btn>
            </div>
          </Field>
          {hw && <p className="font-mono text-[11px] text-acid">{hw}</p>}
        </div>
      </Panel>

      <div className="space-y-5">
        <Panel title="// Telegram alerts" right={<span className="micro">{s.telegram_chat_ids.length ? `${s.telegram_chat_ids.length} chat linked` : "not connected"} · free</span>}>
          <div className="space-y-4">
            <Toggle checked={s.telegram_enabled} onChange={(v) => set("telegram_enabled", v)} label="Send every alert to Telegram (with snapshot)" />
            <ol className="list-decimal space-y-1 pl-5 text-[12px] text-slate-400">
              <li>In Telegram open <span className="text-cyan">@BotFather</span>, send /newbot, pick a name and a username ending in &quot;bot&quot;.</li>
              <li>Paste the token it gives you below.</li>
              <li>Open your new bot, press <span className="text-slate-200">Start</span>, then click <span className="text-slate-200">Connect</span>.</li>
            </ol>
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-[260px] flex-1">
                <Field label="Bot token" hint={s.has_telegram_token ? "Stored - leave empty to keep it" : "Looks like 123456789:AAH..."}>
                  <input className={inputCls} type="password" value={s.telegram_token} placeholder={s.has_telegram_token ? "••••••••" : ""} onChange={(e) => set("telegram_token", e.target.value)} />
                </Field>
              </div>
              <Btn variant="primary" onClick={connectTelegram} disabled={!!busy || (!s.telegram_token && !s.has_telegram_token)}>{busy === "tg" ? "Connecting…" : "Connect"}</Btn>
            </div>
            <p className="font-mono text-[11px] text-slate-500">Linked chat IDs: {s.telegram_chat_ids.length ? s.telegram_chat_ids.join(", ") : "none yet"}</p>
            {tg && <p className="font-mono text-[11px] text-acid">{tg}</p>}
          </div>
        </Panel>
        <Panel title="// SMS alerts" right={<span className="micro">{s.sms_enabled ? "ON" : "OFF"} · 1 SMS per alert</span>}>
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <Toggle checked={s.sms_enabled} onChange={(v) => set("sms_enabled", v)} label="Send SMS on every alert" />
              <Seg value={s.sms_provider} onChange={(v) => set("sms_provider", v)}
                   options={[{ value: "twilio", label: "Twilio" }, { value: "fast2sms", label: "Fast2SMS (India)" }]} />
            </div>
            <Field label="Phone numbers (one per line)"
                   hint={s.sms_provider === "twilio" ? "With country code, e.g. +919876543210. On a Twilio trial, verify each number first." : "10-digit Indian mobile numbers, e.g. 9876543210"}>
              <textarea className={`${inputCls} min-h-[70px]`} value={phones} onChange={(e) => setPhones(e.target.value)} />
            </Field>
            {s.sms_provider === "twilio" ? (
              <div className="grid gap-4 md:grid-cols-3">
                <Field label="Account SID"><input className={inputCls} value={s.twilio_sid} onChange={(e) => set("twilio_sid", e.target.value)} placeholder="ACxxxxxxxx" /></Field>
                <Field label="Auth token" hint={s.has_twilio_token ? "Stored - leave empty to keep it" : "Not set"}>
                  <input className={inputCls} type="password" value={s.twilio_token} placeholder={s.has_twilio_token ? "••••••••" : ""} onChange={(e) => set("twilio_token", e.target.value)} />
                </Field>
                <Field label="Twilio number (from)"><input className={inputCls} value={s.twilio_from} onChange={(e) => set("twilio_from", e.target.value)} placeholder="+1XXXXXXXXXX" /></Field>
              </div>
            ) : (
              <Field label="Fast2SMS API key" hint={s.has_fast2sms_key ? "Stored - leave empty to keep it" : "fast2sms.com → Dev API → API key"}>
                <input className={inputCls} type="password" value={s.fast2sms_key} placeholder={s.has_fast2sms_key ? "••••••••" : ""} onChange={(e) => set("fast2sms_key", e.target.value)} />
              </Field>
            )}
            <p className="font-mono text-[11px] leading-relaxed text-slate-500">
              Example: ALERT CRITICAL: Fire - Main Gate Camera 10:15. Evacuate the area immediately… Call 101, 108, 112.
            </p>
          </div>
        </Panel>
        <Panel title="// Detection">
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="BiGRU model">
              <select className={inputCls} value={s.model} onChange={(e) => set("model", e.target.value)}>
                {s.models_available.map((m) => <option key={m}>{m}</option>)}
              </select>
            </Field>
            <Field label={`Abnormal threshold · ${s.threshold.toFixed(2)}`}>
              <input type="range" min={0.5} max={0.99} step={0.01} value={s.threshold} onChange={num("threshold")} className="w-full accent-cyan-400" />
            </Field>
            <Field label="Confirmation window (checks)"><input className={inputCls} type="number" min={1} max={30} value={s.confirm_window} onChange={num("confirm_window")} /></Field>
            <Field label="Abnormal checks needed"><input className={inputCls} type="number" min={1} max={30} value={s.confirm_hits} onChange={num("confirm_hits")} /></Field>
            <Field label="Cooldown per alert type (s)"><input className={inputCls} type="number" min={5} max={600} value={s.cooldown_s} onChange={num("cooldown_s")} /></Field>
          </div>
        </Panel>
        <Panel title="// Scene recogniser (CLIP) & fire detector">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="flex items-end"><Toggle checked={s.clip_enabled} onChange={(v) => set("clip_enabled", v)} label="Scene recogniser" /></div>
            <Field label={`Scene score to alert · ${s.clip_threshold.toFixed(2)}`}>
              <input type="range" min={0.2} max={0.95} step={0.01} value={s.clip_threshold} onChange={num("clip_threshold")} className="w-full accent-cyan-400" />
            </Field>
            <div className="flex items-end"><Toggle checked={s.fire_enabled} onChange={(v) => set("fire_enabled", v)} label="Fire detector" /></div>
            <Field label="Min fire area (fraction)"><input className={inputCls} type="number" step={0.005} min={0.001} max={0.5} value={s.fire_pixel_ratio} onChange={num("fire_pixel_ratio")} /></Field>
            <Field label="Consecutive frames"><input className={inputCls} type="number" min={1} max={100} value={s.fire_frames_needed} onChange={num("fire_frames_needed")} /></Field>
            <Field label="Min flicker"><input className={inputCls} type="number" step={0.01} min={0} max={1} value={s.fire_flicker_min} onChange={num("fire_flicker_min")} /></Field>
          </div>
        </Panel>
        <Panel title="// Save & test">
          <div className="flex flex-wrap items-center gap-2">
            <Btn variant="primary" onClick={save}>Save settings</Btn>
            <Btn onClick={() => test("email")} disabled={!!busy}>{busy === "email" ? "Sending…" : "Test e-mail"}</Btn>
            <Btn onClick={() => test("telegram")} disabled={!!busy}>{busy === "telegram" ? "Sending…" : "Test Telegram"}</Btn>
            <Btn onClick={() => test("sms")} disabled={!!busy}>{busy === "sms" ? "Sending…" : "Test SMS"}</Btn>
            <Btn onClick={() => test("hardware")} disabled={!!busy}>Test buzzer</Btn>
            <Btn onClick={() => test("popup")} disabled={!!busy}>Test popup</Btn>
          </div>
          {saved && <p className="mt-3 font-mono text-[11px] text-acid">{saved}</p>}
          {!!log.length && <pre className="mt-3 whitespace-pre-wrap font-mono text-[11px] leading-relaxed text-slate-400">{log.join("\n")}</pre>}
        </Panel>
      </div>
    </div>
  );
}
