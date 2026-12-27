#!/usr/bin/env python3
"""
@lisp CAD应用云管理系统 - 邮件通知脚本
使用163邮箱SMTP服务发送开发建议报告
"""

import argparse
import html
import smtplib
import os
import re
import sys
from email.header import Header
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path

# 配置
SMTP_SERVER = "smtp.qq.com"
SMTP_PORT = 465
SENDER_EMAIL = "vitalgg@foxmail.com"
# 需要设置授权码，不是登录密码
# QQ邮箱 -> 设置 -> 账户 -> POP3/SMTP服务 -> 开启 -> 生成授权码
SENDER_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")  # 从环境变量读取
RECEIVER_EMAIL = "vitalgg@foxmail.com"

REPORT_DIR = Path.home() / "atlisp" / "reports"


def load_report(report_path=None):
    """加载报告：显式路径优先，否则取当天/最新的 dev-suggestions。"""
    if report_path:
        p = Path(report_path)
        if p.exists():
            return p.read_text(encoding='utf-8')
        return None
    today = datetime.now().strftime("%Y%m%d")
    report_file = REPORT_DIR / f"dev-suggestions-{today}.md"
    if not report_file.exists():
        # 查找最近的报告
        reports = sorted(REPORT_DIR.glob("dev-suggestions-*.md"), reverse=True)
        if reports:
            report_file = reports[0]
        else:
            return None
    with open(report_file, 'r', encoding='utf-8') as f:
        return f.read()


def markdown_to_html(report_content):
    """Markdown → HTML（优先用 markdown 库，失败时降级为安全的 pre 块）。"""
    try:
        import markdown
        return markdown.markdown(
            report_content,
            extensions=["extra", "sane_lists", "toc"],
            output_format="html5",
        )
    except Exception:
        return "<pre>" + html.escape(str(report_content)) + "</pre>"


def create_email_body(report_content, title="@lisp 开发建议报告"):
    """创建邮件正文（渲染后的 HTML 格式，兼容 Markdown 报告）。"""
    title_html = html.escape(str(title), quote=True)
    body_html = markdown_to_html(report_content or "")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title_html}</title>
  <style>
    body {{ margin: 0; padding: 24px 12px; background: #f3f6fa; color: #1f2937;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
      line-height: 1.7; }}
    .mail-wrap {{ max-width: 920px; margin: 0 auto; background: #fff; border: 1px solid #e3e8f0;
      border-radius: 12px; overflow: hidden; }}
    .mail-head {{ padding: 20px 26px; background: linear-gradient(135deg, #1e3a8a, #2563eb);
      color: #fff; }}
    .mail-title {{ font-size: 20px; font-weight: 700; line-height: 1.35; }}
    .mail-meta {{ margin-top: 4px; font-size: 12px; opacity: .86; }}
    .md-body {{ padding: 22px 26px; font-size: 14px; line-height: 1.72; color: #1f2937; }}
    .md-body h1 {{ font-size: 21px; margin: 18px 0 10px; padding-bottom: 7px;
      border-bottom: 2px solid #dbe4f0; color: #111827; }}
    .md-body h2 {{ font-size: 17px; margin: 20px 0 8px; padding-bottom: 5px;
      border-bottom: 1px solid #e5eaf2; color: #1e3a8a; }}
    .md-body h3 {{ font-size: 15px; margin: 16px 0 6px; color: #334155; }}
    .md-body h4 {{ font-size: 14px; margin: 14px 0 5px; color: #475569; }}
    .md-body p {{ margin: 8px 0; }}
    .md-body ul, .md-body ol {{ margin: 8px 0; padding-left: 24px; }}
    .md-body li {{ margin: 4px 0; }}
    .md-body code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12.5px; background: #eef2f7; color: #0f172a; padding: 1px 5px;
      border-radius: 4px; }}
    .md-body pre {{ margin: 10px 0; padding: 12px 14px; background: #0f172a; color: #e2e8f0;
      border-radius: 8px; overflow-x: auto; font-size: 12px; line-height: 1.6; }}
    .md-body pre code {{ background: transparent; color: inherit; padding: 0; font-size: inherit; }}
    .md-body blockquote {{ margin: 10px 0; padding: 8px 14px; border-left: 4px solid #60a5fa;
      background: #eff6ff; color: #475569; }}
    .md-body blockquote p {{ margin: 4px 0; }}
    .md-body table {{ border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 13px; }}
    .md-body th, .md-body td {{ border: 1px solid #dbe2ec; padding: 7px 9px;
      text-align: left; vertical-align: top; }}
    .md-body th {{ background: #eef4fb; color: #334155; font-weight: 600; }}
    .md-body tr:nth-child(even) td {{ background: #f8fafc; }}
    .md-body a {{ color: #2563eb; }}
    .md-body img {{ max-width: 100%; height: auto; border-radius: 8px; }}
    .md-body hr {{ border: 0; border-top: 1px solid #dbe2ec; margin: 16px 0; }}
    .mail-foot {{ padding: 14px 26px; border-top: 1px solid #e6eaf0; background: #f8fafc;
      color: #64748b; font-size: 12px; line-height: 1.7; }}
  </style>
</head>
<body>
  <div class="mail-wrap">
    <div class="mail-head">
      <div class="mail-title">{title_html}</div>
      <div class="mail-meta">atlisp-worker · {html.escape(now)}</div>
    </div>
    <div class="md-body">{body_html}</div>
    <div class="mail-foot">
      此邮件由自动生成脚本发送 · 报告位置：~/atlisp/reports/ · 查看命令：make suggestions-latest
    </div>
  </div>
</body>
</html>
"""


def send_email(subject, html_content, plain_text=None):
    """发送邮件（multipart/alternative：纯文本 + HTML）"""
    if not SENDER_PASSWORD:
        print("错误: 未设置邮箱密码")
        print("请设置环境变量: export EMAIL_PASSWORD='你的163授权码'")
        print("或修改脚本中的 SENDER_PASSWORD")
        return False
    
    msg = MIMEMultipart('alternative')
    msg['Subject'] = Header(subject, 'utf-8')
    msg['From'] = SENDER_EMAIL
    msg['To'] = RECEIVER_EMAIL
    msg['MIME-Version'] = '1.0'

    # 纯文本兜底 + HTML 正文（支持 Markdown 报告渲染）
    if plain_text is None:
        plain_text = html.unescape(re.sub(r"<[^>]+>", " ", html_content))
    msg.attach(MIMEText(plain_text, 'plain', 'utf-8'))
    msg.attach(MIMEText(html_content, 'html', 'utf-8'))
    
    try:
        # 使用SSL连接
        with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())
        print(f"邮件已发送到 {RECEIVER_EMAIL}")
        # 显式成功日志（正向证据：不再只能靠 email-fail.log 未增长间接推断送达）
        try:
            sent_log = Path.home() / "atlisp" / "logs" / "email-sent.log"
            sent_log.parent.mkdir(parents=True, exist_ok=True)
            with sent_log.open("a", encoding="utf-8") as fh:
                fh.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} OK to={RECEIVER_EMAIL} subject={subject}\n")
        except OSError:
            pass
        return True
    except Exception as e:
        print(f"发送失败: {e}")
        return False


def main():
    """主函数"""
    ap = argparse.ArgumentParser(description="发送报告邮件")
    ap.add_argument("--report", help="报告文件路径（默认：当天/最新的 dev-suggestions-*.md）")
    ap.add_argument("--title", default="@lisp 开发建议报告", help="邮件标题（同时作为主题前缀）")
    args = ap.parse_args()

    print("正在生成邮件...")

    # 加载报告
    report = load_report(args.report)
    if not report:
        print(f"未找到报告: {args.report or 'dev-suggestions-*.md'}")
        return 1

    # 创建邮件内容
    html_content = create_email_body(report, args.title)

    # 发送邮件
    today = datetime.now().strftime("%Y-%m-%d")
    subject = f"{args.title} - {today}"

    if send_email(subject, html_content, report):
        print("通知完成")
        return 0
    else:
        print("通知失败，请检查邮箱配置")
        return 1


if __name__ == "__main__":
    sys.exit(main())