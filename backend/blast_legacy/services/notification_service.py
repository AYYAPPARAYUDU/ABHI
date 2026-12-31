"""
Notification Service — Email + SMS alerts after video creation.
Email: ayyapparayudu.ravuvari@gmail.com
Phone: 9390598938 (India) via Fast2SMS
"""
import os
import asyncio
import aiosmtplib
import httpx
from email.message import EmailMessage
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

NOTIFY_EMAIL = os.getenv("NOTIFY_EMAIL", "ayyapparayudu.ravuvari@gmail.com")
GMAIL_SENDER = os.getenv("GMAIL_SENDER", "ayyapparayudu.ravuvari@gmail.com")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "")
NOTIFY_PHONE = os.getenv("NOTIFY_PHONE", "9390598938")


class NotificationService:

    @staticmethod
    async def send_email(subject: str, body_html: str, body_text: str = "") -> dict:
        """Send email via Gmail SMTP using App Password."""
        if not GMAIL_APP_PASSWORD or GMAIL_APP_PASSWORD == "your_gmail_app_password_here":
            print("[Notify] Email skipped — GMAIL_APP_PASSWORD not configured")
            return {"success": False, "reason": "Gmail App Password not configured"}

        try:
            msg = EmailMessage()
            msg["From"] = GMAIL_SENDER
            msg["To"] = NOTIFY_EMAIL
            msg["Subject"] = subject

            # Set plain text fallback
            msg.set_content(body_text or body_html)
            # Set HTML version
            msg.add_alternative(body_html, subtype="html")

            await aiosmtplib.send(
                msg,
                hostname="smtp.gmail.com",
                port=465,
                use_tls=True,
                username=GMAIL_SENDER,
                password=GMAIL_APP_PASSWORD,
            )
            print(f"[Notify] ✅ Email sent to {NOTIFY_EMAIL}: {subject}")
            return {"success": True, "to": NOTIFY_EMAIL}

        except Exception as e:
            print(f"[Notify] ❌ Email error: {e}")
            return {"success": False, "error": str(e)}

    @staticmethod
    async def send_sms(message: str) -> dict:
        """Send SMS via Fast2SMS API (Indian numbers, free tier available)."""
        if not FAST2SMS_API_KEY or FAST2SMS_API_KEY == "your_fast2sms_api_key_here":
            print("[Notify] SMS skipped — FAST2SMS_API_KEY not configured")
            return {"success": False, "reason": "Fast2SMS API key not configured"}

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://www.fast2sms.com/dev/bulkV2",
                    headers={
                        "authorization": FAST2SMS_API_KEY,
                        "Content-Type": "application/json",
                    },
                    json={
                        "route": "q",
                        "message": message[:160],  # SMS limit
                        "language": "english",
                        "flash": 0,
                        "numbers": NOTIFY_PHONE,
                    }
                )
                data = resp.json()
                if data.get("return"):
                    print(f"[Notify] ✅ SMS sent to {NOTIFY_PHONE}")
                    return {"success": True, "to": NOTIFY_PHONE, "response": data}
                else:
                    print(f"[Notify] ❌ SMS failed: {data}")
                    return {"success": False, "response": data}

        except Exception as e:
            print(f"[Notify] ❌ SMS error: {e}")
            return {"success": False, "error": str(e)}

    @staticmethod
    async def notify_video_created(video_title: str, video_details: dict = None) -> dict:
        """Send both email and SMS when a new video is created/ready."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        details = video_details or {}
        
        # --- Email ---
        email_html = f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #050510; color: #eaeaff; margin: 0; padding: 0; }}
    .container {{ max-width: 600px; margin: 0 auto; background: linear-gradient(135deg, #0a0a18, #0f0f22); border: 1px solid rgba(0,229,195,0.2); border-radius: 16px; overflow: hidden; }}
    .header {{ background: linear-gradient(135deg, #00e5c3, #7c3aed, #ec4899); padding: 32px; text-align: center; }}
    .header h1 {{ color: #fff; margin: 0; font-size: 28px; letter-spacing: 2px; }}
    .header p {{ color: rgba(255,255,255,0.8); margin: 8px 0 0; }}
    .body {{ padding: 32px; }}
    .title {{ color: #00e5c3; font-size: 22px; font-weight: 700; margin-bottom: 16px; }}
    .info-row {{ display: flex; justify-content: space-between; padding: 12px 0; border-bottom: 1px solid rgba(255,255,255,0.06); }}
    .label {{ color: #6565a0; font-size: 13px; }}
    .value {{ color: #eaeaff; font-size: 13px; font-weight: 600; }}
    .cta {{ display: block; text-align: center; margin: 24px 0; padding: 14px 32px; background: linear-gradient(135deg, #00e5c3, #7c3aed); color: #050510; border-radius: 8px; text-decoration: none; font-weight: 700; font-size: 16px; }}
    .footer {{ padding: 16px 32px; border-top: 1px solid rgba(255,255,255,0.06); text-align: center; color: #6565a0; font-size: 12px; }}
    .badge {{ display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 700; background: linear-gradient(135deg, rgba(16,185,129,0.2), rgba(16,185,129,0.1)); color: #10b981; border: 1px solid rgba(16,185,129,0.3); }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>🚀 BLAST AI</h1>
      <p>BLAST Channel Automation System</p>
    </div>
    <div class="body">
      <div style="text-align:center; margin-bottom:20px;">
        <span class="badge">✅ VIDEO READY</span>
      </div>
      <div class="title">🎬 {video_title}</div>
      <div class="info-row">
        <span class="label">📅 Created At</span>
        <span class="value">{now}</span>
      </div>
      <div class="info-row">
        <span class="label">📺 Channel</span>
        <span class="value">BLAST (@BLAST.5)</span>
      </div>
      {"<div class='info-row'><span class='label'>🔗 Video URL</span><span class='value'>" + details.get('url', 'Pending upload') + "</span></div>" if details.get('url') else ""}
      {"<div class='info-row'><span class='label'>👁️ Views</span><span class='value'>" + str(details.get('views', '0')) + "</span></div>" if details.get('views') else ""}
      <p style="color:#a8a8cc; margin-top:24px;">
        Your Krishna AI Agent has successfully completed the content pipeline. 
        The video has been processed and is ready for review or auto-upload.
      </p>
      <a href="http://localhost:4200" class="cta">🎮 Open Dashboard</a>
    </div>
    <div class="footer">
      Blast AI YouTube Automation System | BLAST Channel<br>
      This is an automated notification from your Krishna AI Agent.
    </div>
  </div>
</body>
</html>
"""
        email_text = f"""
BLAST AI — Video Ready Notification
==========================================
Video: {video_title}
Created: {now}
Channel: BLAST (@BLAST.5)
URL: {details.get('url', 'Pending upload')}

Your Krishna AI Agent has completed the content pipeline.
Open dashboard: http://localhost:4200
"""
        email_result = await NotificationService.send_email(
            subject=f"🎬 New Video Ready: {video_title[:50]}",
            body_html=email_html,
            body_text=email_text
        )

        # --- SMS ---
        sms_message = (
            f"[BLAST AI] 🎬 Video Ready!\n"
            f"'{video_title[:60]}'\n"
            f"BLAST Channel - {now}\n"
            f"Open: localhost:4200"
        )
        sms_result = await NotificationService.send_sms(sms_message)

        return {
            "email": email_result,
            "sms": sms_result,
            "video_title": video_title,
            "timestamp": now,
        }

    @staticmethod
    async def notify_pipeline_complete(pipeline_summary: dict) -> dict:
        """Notify when pipeline run completes."""
        video_title = pipeline_summary.get("topic", "New AI Video")
        return await NotificationService.notify_video_created(video_title, pipeline_summary)

    @staticmethod
    async def send_test_notification() -> dict:
        """Send a test notification to verify config."""
        return await NotificationService.notify_video_created(
            "Test Video — System Check",
            {"url": "http://localhost:4200", "views": 0}
        )

    @staticmethod
    async def notify_drive_upload(
        upload_results: list,
        total_queued: int = 0,
        remaining: int = 0,
    ) -> dict:
        """Send email report after Drive→YouTube upload pipeline completes."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        success_count = sum(1 for r in upload_results if r.get("success"))
        fail_count = len(upload_results) - success_count

        # Build video rows HTML
        video_rows = ""
        for r in upload_results:
            status_badge = (
                '<span style="background:rgba(16,185,129,0.2);color:#10b981;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:700;">✅ UPLOADED</span>'
                if r.get("success")
                else '<span style="background:rgba(239,68,68,0.2);color:#ef4444;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:700;">❌ FAILED</span>'
            )
            video_url = r.get("video_url", "#")
            video_rows += f"""
            <tr style="border-bottom:1px solid rgba(255,255,255,0.06);">
              <td style="padding:12px;color:#eaeaff;font-size:13px;font-weight:600;">{r.get('filename', 'Unknown')[:40]}</td>
              <td style="padding:12px;text-align:center;">{status_badge}</td>
              <td style="padding:12px;color:#00e5c3;font-size:12px;">
                {'<a href="' + video_url + '" style="color:#00e5c3;text-decoration:none;">' + video_url + '</a>' if r.get("success") else r.get("error", "N/A")[:50]}
              </td>
              <td style="padding:12px;color:#a8a8cc;font-size:12px;text-align:center;">{r.get('scheduled_time', 'N/A')}</td>
            </tr>
            """

        email_html = f"""
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;background:#050510;color:#eaeaff;margin:0;padding:0;">
  <div style="max-width:650px;margin:0 auto;background:linear-gradient(135deg,#0a0a18,#0f0f22);border:1px solid rgba(0,229,195,0.2);border-radius:16px;overflow:hidden;">
    <div style="background:linear-gradient(135deg,#f43f5e,#7c3aed,#06b6d4);padding:28px;text-align:center;">
      <h1 style="color:#fff;margin:0;font-size:24px;letter-spacing:2px;">📁 Drive Pipeline Report</h1>
      <p style="color:rgba(255,255,255,0.8);margin:8px 0 0;font-size:14px;">BLAST Channel · Daily Auto-Upload</p>
    </div>

    <div style="padding:28px;">
      <!-- Stats Row -->
      <div style="display:flex;gap:12px;margin-bottom:24px;">
        <div style="flex:1;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.2);border-radius:12px;padding:16px;text-align:center;">
          <div style="font-size:28px;font-weight:900;color:#10b981;">{success_count}</div>
          <div style="font-size:11px;color:#6565a0;text-transform:uppercase;letter-spacing:1px;">Uploaded</div>
        </div>
        <div style="flex:1;background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);border-radius:12px;padding:16px;text-align:center;">
          <div style="font-size:28px;font-weight:900;color:#ef4444;">{fail_count}</div>
          <div style="font-size:11px;color:#6565a0;text-transform:uppercase;letter-spacing:1px;">Failed</div>
        </div>
        <div style="flex:1;background:rgba(124,58,237,0.08);border:1px solid rgba(124,58,237,0.2);border-radius:12px;padding:16px;text-align:center;">
          <div style="font-size:28px;font-weight:900;color:#7c3aed;">{remaining}</div>
          <div style="font-size:11px;color:#6565a0;text-transform:uppercase;letter-spacing:1px;">Remaining</div>
        </div>
      </div>

      <!-- Video Table -->
      <table style="width:100%;border-collapse:collapse;margin-bottom:20px;">
        <thead>
          <tr style="border-bottom:2px solid rgba(124,58,237,0.3);">
            <th style="padding:10px;text-align:left;color:#6565a0;font-size:11px;text-transform:uppercase;letter-spacing:1px;">Video</th>
            <th style="padding:10px;text-align:center;color:#6565a0;font-size:11px;text-transform:uppercase;">Status</th>
            <th style="padding:10px;text-align:left;color:#6565a0;font-size:11px;text-transform:uppercase;">YouTube Link</th>
            <th style="padding:10px;text-align:center;color:#6565a0;font-size:11px;text-transform:uppercase;">Time</th>
          </tr>
        </thead>
        <tbody>
          {video_rows}
        </tbody>
      </table>

      <div style="background:rgba(255,255,255,0.03);border:1px solid rgba(255,255,255,0.06);border-radius:10px;padding:14px;margin-bottom:20px;">
        <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
          <span style="color:#6565a0;font-size:12px;">📅 Report Date</span>
          <span style="color:#eaeaff;font-size:12px;font-weight:600;">{now}</span>
        </div>
        <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
          <span style="color:#6565a0;font-size:12px;">📺 Channel</span>
          <span style="color:#eaeaff;font-size:12px;font-weight:600;">BLAST (@BLAST.5)</span>
        </div>
        <div style="display:flex;justify-content:space-between;">
          <span style="color:#6565a0;font-size:12px;">📂 Videos in Drive</span>
          <span style="color:#eaeaff;font-size:12px;font-weight:600;">{remaining + total_queued} total</span>
        </div>
      </div>

      <a href="http://localhost:4200/drive-videos" style="display:block;text-align:center;padding:14px 32px;background:linear-gradient(135deg,#f43f5e,#7c3aed);color:#fff;border-radius:8px;text-decoration:none;font-weight:700;font-size:15px;">🎮 Open Drive Pipeline Dashboard</a>
    </div>

    <div style="padding:14px 28px;border-top:1px solid rgba(255,255,255,0.06);text-align:center;color:#6565a0;font-size:11px;">
      Blast AI Drive Pipeline · BLAST Channel · Automated Daily Report
    </div>
  </div>
</body>
</html>
"""

        email_text = f"""
BLAST AI — Drive Pipeline Report
==========================================
Date: {now}
Uploaded: {success_count} | Failed: {fail_count} | Remaining: {remaining}
Channel: BLAST (@BLAST.5)

Videos:
{chr(10).join(f"  - {r.get('filename', 'Unknown')}: {'✅ ' + r.get('video_url', '') if r.get('success') else '❌ ' + r.get('error', 'Failed')}" for r in upload_results)}

Dashboard: http://localhost:4200/drive-videos
"""

        email_result = await NotificationService.send_email(
            subject=f"📁 Drive Pipeline: {success_count}/{len(upload_results)} uploaded · {now[:10]}",
            body_html=email_html,
            body_text=email_text,
        )

        return {
            "email": email_result,
            "success_count": success_count,
            "fail_count": fail_count,
        }

