"""
Prompt Library — Centralized repository for all AI prompts used in Blast.
These are the production-ready prompts designed for the Indian Tech Niche.
"""

class PromptLibrary:
    @staticmethod
    def get_script_generation_prompt(topic: str, channel_name: str, duration_mins: int) -> str:
        words = duration_mins * 150
        return f"""You are an expert YouTube scriptwriter for {channel_name}, a top Indian tech channel.

Write a complete {duration_mins}-minute YouTube video script about: "{topic}"
Target Audience: Indian tech enthusiasts, developers, and students.
Language: English with occasional Hindi words (like "jugaad", "samjho", "dhyan se dekho") for natural flow.
Word Count: Approximately {words} words.

Format Requirements:
- Use [HOOK 0:00-0:30] for timestamps and sections.
- Include visual cues like [VISUAL: Show screen recording of X].
- Keep the tone energetic, clear, and highly engaging.

Structure:
1. Hook (0:00-0:30) - Pattern interrupt, promise immense value.
2. Intro (0:30-1:30) - Establish credibility, explain what they will learn.
3. Main Content - Break down the topic into 3-4 clear, actionable steps.
4. Insights - Share a pro-tip or "secret" not commonly known.
5. Outro - Summarize and give a strong Call to Action (Subscribe & Comment).
"""

    @staticmethod
    def get_seo_optimization_prompt(title: str, description_context: str = "") -> str:
        return f"""You are a YouTube SEO expert specializing in the Indian Tech niche.

Optimize the metadata for this video to maximize CTR and Search Ranking.
Current Title: "{title}"
Context: "{description_context}"

Return ONLY a JSON object in this exact format, with no markdown formatting:
{{
  "optimized_title": "High CTR Title (under 60 chars)",
  "optimized_description": "First 3 lines must be highly engaging. Include timestamps, resources, and 3 paragraphs of SEO-rich text.",
  "tags": ["15 highly searched tags"],
  "hashtags": ["#3RelevantHashtags"],
  "thumbnail_text": "Catchy 3-5 word text for the thumbnail",
  "ctr_score": 95,
  "seo_score": 98
}}
"""

    @staticmethod
    def get_affiliate_discovery_prompt(topic: str, keywords: list) -> str:
        kw_str = ", ".join(keywords)
        return f"""You are an expert affiliate marketer for Indian tech audiences.

Recommend 5-8 highly relevant affiliate products for a video about:
Topic: "{topic}"
Keywords: {kw_str}

Focus on products available in India (Amazon India, software SaaS, tech courses).

Return ONLY a JSON array in this exact format, no markdown:
[
  {{
    "product_name": "Name",
    "category": "software|hardware|course|book|service",
    "affiliate_network": "amazon|impact|custom",
    "product_url": "https://example.com",
    "commission_rate": 5.0,
    "price_inr": 1500,
    "relevance_score": 95,
    "relevance_reason": "Why it fits this video perfectly",
    "integration_method": "How to mention it naturally in the video script",
    "estimated_earnings_per_1k_views": 100
  }}
]
"""

    @staticmethod
    def get_calendar_generation_prompt(days: int, niche: str, frequency: int, start_date: str) -> str:
        return f"""You are a YouTube Channel Strategist for an Indian Tech channel.

Create a {days}-day content calendar.
Niche: {niche}
Upload Frequency: {frequency} videos per week.
Start Date: {start_date}

Balance the content between:
- Search-based (Evergreen tutorials)
- Trend-based (Tech news, new AI tools)
- High-retention (Deep dives, case studies)
- YouTube Shorts (Quick tips)

Return ONLY a JSON array of the planned videos, no markdown:
[
  {{
    "date": "YYYY-MM-DD",
    "day": "Monday",
    "upload_time": "18:00",
    "video_title": "Catchy Title",
    "topic": "Core Subject",
    "content_type": "tutorial|news|deep-dive|short",
    "target_duration": 10,
    "predicted_views": 15000,
    "keywords": ["kw1", "kw2"],
    "affiliate_products": ["Product idea"],
    "trending_reason": "Why this topic makes sense right now"
  }}
]
"""

    @staticmethod
    def get_repurpose_shorts_prompt(title: str, description: str) -> str:
        return f"""You are a Viral YouTube Shorts Producer.

Analyze this long-form video and extract 3-5 highly engaging segments that can be turned into 15-60 second YouTube Shorts.
Video Title: "{title}"
Description: "{description}"

Focus on segments that have a strong hook, self-contained value, and a satisfying conclusion.

Return ONLY a JSON array, no markdown:
[
  {{
    "title": "Short Title",
    "hook": "The exact opening line to grab attention",
    "start_time": "MM:SS",
    "end_time": "MM:SS",
    "topic": "What the short is about",
    "viral_score": 95,
    "hashtags": ["#tag1", "#tag2"]
  }}
]
"""

    @staticmethod
    def get_repurpose_blog_prompt(title: str, description: str) -> str:
        return f"""You are an SEO Content Writer for a Tech Blog.

Convert this YouTube video into a comprehensive, SEO-optimized blog post (approx 1000-1500 words).
Video Title: "{title}"
Context: "{description}"

Structure:
- Catchy Headline (H1)
- Meta Description (160 chars max)
- Engaging Introduction
- Well-structured Body with H2 and H3 headings
- Bullet points for readability
- Conclusion with a Call to Action

Return the output in Markdown format.
"""

    # ── PROMPT 5: Viral Growth Strategies ────────────────────────────────────
    @staticmethod
    def get_viral_growth_prompt(channel_name: str, current_subs: int, target_subs: int) -> str:
        return f"""You are a viral YouTube growth strategist specializing in Indian tech channels.

Channel: {channel_name}
Current Subscribers: {current_subs:,}
Target: {target_subs:,} subscribers

Analyze and provide:
1. Top 5 viral content formats performing best in Indian tech niche RIGHT NOW
2. Collaboration opportunities (other Indian tech creators at similar level)
3. 3 thumbnail styles with proven CTR data
4. Optimal posting schedule for Indian audience timezone (IST)
5. One "growth hack" tactic to gain 1,000 subs in 30 days

Return ONLY JSON, no markdown:
{{
  "viral_formats": [{{"format":"name","example_title":"..","avg_views":50000,"why_it_works":"..."}}],
  "collaborations": [{{"creator":"..","handle":"..","reason":"..","estimated_impact":5000}}],
  "thumbnail_styles": [{{"style":"..","ctr_benchmark":"8%","description":".."}}],
  "posting_schedule": {{"best_days":["Tuesday","Friday"],"best_time":"6 PM IST","frequency":"3/week"}},
  "growth_hack": {{"tactic":"..","effort":"low|medium|high","expected_result":"..","time_to_see_results":"2 weeks"}}
}}"""

    # ── PROMPT 6: Monetization Optimization ───────────────────────────────────
    @staticmethod
    def get_monetization_prompt(channel_name: str, monthly_views: int, niche: str) -> str:
        return f"""You are a YouTube monetization expert focused on maximizing revenue for Indian creators.

Channel: {channel_name}
Monthly Views: {monthly_views:,}
Niche: {niche}

Provide a complete monetization strategy covering:
1. AdSense RPM optimization (ideal video length, topic, audience geography)
2. Top 5 affiliate programs for this niche available in India (with commission rates)
3. Sponsorship pricing calculator (how much to charge brands)
4. Digital product ideas (courses, templates) that match this audience
5. Channel membership tier suggestions

Return ONLY JSON, no markdown:
{{
  "adsense": {{"optimal_length_mins":14,"ideal_topics":[".."],"geo_strategy":"..","expected_rpm_usd":2.5}},
  "affiliate_programs": [{{"network":"..","niche_fit":"..","commission":8,"signup_url":"..","estimated_monthly_inr":5000}}],
  "sponsorship_pricing": {{"per_integration_usd":500,"per_dedicated_video_usd":1500,"per_30_days_usd":2500}},
  "digital_products": [{{"idea":"..","price_inr":999,"effort":"low|medium|high","platform":"Gumroad|Teachable"}}],
  "memberships": [{{"tier":"..","price_inr":99,"perks":[".."],"target_conversion_pct":2}}]
}}"""

    # ── PROMPT 7: Voice Command Intent Parsing ────────────────────────────────
    @staticmethod
    def get_voice_intent_prompt(command: str, context: str = "") -> str:
        return f"""You are the intent parser for Krishna, an AI assistant for YouTube creators.

User voice command: "{command}"
Current context: "{context}"

Parse the intent and return a structured action plan. Supported actions:
- navigate: go to a page/section
- generate_script: create a video script
- run_pipeline: start content automation
- show_analytics: display channel stats
- create_content: generate SEO/thumbnails/ideas
- answer_question: general knowledge response
- system_control: OS-level actions (open app, search, etc.)

Return ONLY JSON:
{{
  "intent": "navigate|generate_script|run_pipeline|show_analytics|create_content|answer_question|system_control",
  "confidence": 0.95,
  "extracted_entities": {{"topic":"..","duration_mins":10,"page":".."}},
  "action": {{"type":"..","params":{{}}}},
  "response_text": "What Krishna should say back to the user",
  "requires_confirmation": false
}}"""

    # ── PROMPT 8: Thumbnail Concept Generator ─────────────────────────────────
    @staticmethod
    def get_thumbnail_prompt(title: str, topic: str, channel_name: str) -> str:
        return f"""You are a YouTube thumbnail designer and conversion rate optimizer.

Video Title: "{title}"
Topic: {topic}
Channel: {channel_name} (Indian Tech Channel)

Generate 3 distinct thumbnail concepts optimized for high CTR (target 10%+).
Each concept should be unique in style: emotional, curiosity-gap, and data-driven.

Return ONLY JSON, no markdown:
[
  {{
    "concept_name": "Shock & Awe",
    "style": "emotional|curiosity-gap|data-driven",
    "background_color": "#FF0000",
    "text_overlay": "Short punchy text (max 5 words)",
    "facial_expression": "shocked|excited|serious|none",
    "visual_elements": ["laptop", "money stack", "AI brain"],
    "color_scheme": ["#FF0000", "#FFFFFF", "#000000"],
    "predicted_ctr": "12%",
    "why_it_works": "Creates curiosity gap forcing click",
    "canva_prompt": "Canva-ready description for designer"
  }}
]"""
