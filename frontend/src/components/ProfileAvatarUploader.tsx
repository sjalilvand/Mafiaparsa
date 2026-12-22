import React, { useState } from "react";
import { api } from "../api";

interface Props {
  currentUrl?: string;
  onUpdated?: (url: string) => void;
}

export const ProfileAvatarUploader: React.FC<Props> = ({ currentUrl, onUpdated }) => {
  const [preview, setPreview] = useState<string>(currentUrl || "")
  const [status, setStatus] = useState<string>("")
  const [busy, setBusy] = useState(false)

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.type.startsWith("image/")) {
      setStatus("لطفاً یک فایل تصویری انتخاب کنید.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setStatus("حجم تصویر باید کمتر از ۲ مگابایت باشد.");
      return;
    }

    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = String(reader.result || "");
      setPreview(dataUrl);
      setBusy(true);
      setStatus("");
      try {
        const form = new FormData();
        form.append("file", file);
        const res = await api<{ avatar_url?: string; url?: string }>("/api/users/me/avatar", {
          method: "POST",
          body: form,
        });
        const finalUrl = res?.avatar_url || res?.url || dataUrl;
        setPreview(finalUrl);
        onUpdated?.(finalUrl);
        setStatus("تصویر پروفایل/آواتار روی سرور ذخیره شد.");
      } catch (err) {
        // fallback محلی در صورت نبود اندپوینت آپلود روی سرور
        localStorage.setItem("mafiaparsa_custom_avatar", dataUrl);
        onUpdated?.(dataUrl);
        setStatus(`ذخیره محلی انجام شد (${(err as Error).message}).`);
      } finally {
        setBusy(false)
      }
    };
    reader.readAsDataURL(file);
  };

  const removePhoto = async () => {
    setBusy(true)
    setStatus("")
    try {
      await api("/api/users/me/avatar", { method: "DELETE" })
      setPreview("")
      onUpdated?.("")
      setStatus("عکس پروفایل حذف شد.")
    } catch (err) {
      setStatus((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div dir="rtl" style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap", marginTop: 12 }}>
      <img
        src={preview || "/default-avatar.png"}
        alt="آواتار کاربر"
        onError={(e) => {
          (e.currentTarget as HTMLImageElement).src = "/default-avatar.png";
        }}
        style={{
          width: 72,
          height: 72,
          borderRadius: "50%",
          objectFit: "cover",
          border: "2px solid #f59e0b",
          background: "#18181b",
        }}
      />
      <div>
        <label className="btn small primary" style={{ cursor: "pointer" }}>
          {busy ? "در حال آپلود…" : "انتخاب عکس پروفایل / آواتار"}
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={handleFile} hidden disabled={busy} />
        </label>
        {preview && (
          <button type="button" className="btn small" style={{ marginRight: 8 }} disabled={busy} onClick={() => void removePhoto()}>
            حذف عکس
          </button>
        )}
        <div style={{ fontSize: 12, color: "#fde68a", marginTop: 6 }}>
          {status || "PNG / JPG / WebP — حداکثر ۲ مگابایت؛ روی سرور ذخیره می‌شود و با git update پاک نمی‌شود."}
        </div>
      </div>
    </div>
  );
};
