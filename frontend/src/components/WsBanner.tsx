import React from 'react'
import type { SocketStatus } from '../ws'

// زنجیره اتصال زنده را برای کاربر قابل مشاهده می‌کند — وقتی WebSocket از پشت
// پروکسی عبور نمی‌کند، دیگر صفحه بی‌صدا «در انتظار» نمی‌ماند.
export const WsBanner: React.FC<{ status: SocketStatus | null }> = ({ status }) => {
  if (!status || status === 'open' || status === 'connecting') return null
  if (status === 'reconnecting') {
    return (
      <div
        dir="rtl"
        style={{
          maxWidth: 1080,
          margin: '12px auto 0',
          padding: '10px 16px',
          borderRadius: 14,
          background: 'rgba(180,83,9,0.25)',
          border: '1px solid rgba(251,191,36,0.6)',
          color: '#fde68a',
          fontSize: 13,
          fontWeight: 700,
          textAlign: 'center',
        }}
      >
        ⏳ اتصال زنده قطع شده — در حال تلاش مجدد…
      </div>
    )
  }
  return (
    <div
      dir="rtl"
      style={{
        maxWidth: 1080,
        margin: '12px auto 0',
        padding: '14px 18px',
        borderRadius: 14,
        background: 'rgba(153,27,27,0.3)',
        border: '1px solid rgba(239,68,68,0.65)',
        color: '#fecaca',
        fontSize: 13,
        fontWeight: 700,
        lineHeight: 2,
        textAlign: 'center',
      }}
    >
      ⚠️ اتصال زنده (WebSocket) برقرار نشد — شروع بازی و رویدادها به‌روزرسانی زنده نمی‌شوند.
      <br />
      اگر از دامنه (مثلاً mafia.roseddoctor.ir) وارد شده‌اید، پروکسی شما باید WebSocket را عبور دهد
      (راهنما: فایل <b>deploy\WINDOWS.md</b> بخش «پروکسی و WebSocket»).
      راه سریع: با آدرس مستقیم سرور وارد شوید، مثل <b>http://IP-سرور:8030</b>
    </div>
  )
}
