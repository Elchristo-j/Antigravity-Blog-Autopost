import json
import google.generativeai as genai

def clean_and_parse_json(text):
    """
    モデルの出力テキストから、最外殻の { から } までの部分を切り出し、
    余計なマークダウン記号や説明テキストを除去して安全にJSONとしてパースします。
    """
    text = text.strip()
    
    # 最初の { と 最後の } のインデックスを探す
    start_idx = text.find("{")
    end_idx = text.rfind("}")
    
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        # { } が見つからない場合は通常のパースを試みる
        return json.loads(text)
        
    # JSON部分のみを抽出
    json_str = text[start_idx:end_idx + 1]
    return json.loads(json_str)

def generate_article(site_type, keyword, research_summary, api_key):
    """
    収集された調査データに基づき、Gemini APIを利用して高品質なSEOブログ記事を生成します。
    ユーザーのご要望に合わせ、以下の2段階プロセス（壁打ち・ファクトチェック・誹謗中傷チェック）を踏みます。
    1. ドラフト（草案）生成（目標2,000文字）
    2. ファクトチェック＆校正・修正（虚偽内容や誹謗中傷の徹底排除）
    """
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('models/gemini-flash-latest')
    
    # 調査データのテキスト化
    research_text = ""
    for item in research_summary:
        research_text += f"■ 情報源: {item['title']} ({item['url']})\n"
        research_text += f"スニペット: {item['snippet']}\n"
        if item.get('full_content'):
            research_text += f"詳細本文:\n{item['full_content'][:1200]}\n"
        research_text += "\n"

    # --------------------------------------------------
    # ステップ 1: ドラフト生成プロンプト
    # --------------------------------------------------
    if site_type == "trend":
        role_description = (
            "あなたは非常に優秀な芸能ジャーナリストであり、プロのWebライターです。\n"
            "量産型の個人ブログでよく見られる「中身のない推測」「いかがでしたか？などの定型文」は絶対に避けてください。\n"
            "客観的な事実整理に基づいた読み応えのある人物紹介・時事ニュース解説記事を【2,000文字程度】の長文で詳しく執筆してください。"
        )
        writing_instructions = (
            "1. 読者の関心を惹く、クリックされやすく自然なブログタイトルを設定してください。\n"
            "2. 導入部では、その人物（または話題）がなぜ今注目されているかを明確にします。\n"
            "3. 構成案: 「現在の注目の理由」「プロフィールとこれまでの主な経歴」「知られざる魅力や独自のエピソード」「今後の展望・活動予定」といった論理的で見出し（H2, H3）を立てた構成にしてください。\n"
            "4. まとめとして安易な『いかがでしたか？』は使わず、今後の活躍への期待や社会的な意義を客観的に総括してください。"
        )
    else: # niche_aircon
        role_description = (
            "あなたは空調設備・エアコンのプロフェッショナル技術者であり、暮らしの知恵を優しく教えるライターです。\n"
            "一般世帯の「エアコンのトラブル」「電気代」「掃除」といった悩みに答える解説記事を【2,000文字程度】で詳しく執筆してください。"
        )
        writing_instructions = (
            "1. 悩みを抱える人がGoogle検索から流入しやすく、安心感を与えるタイトルを設定してください。\n"
            "2. 導入部では、読者の悩み（例：冷風が出ない、電気代が上がった等）に共感します。\n"
            "3. 構成案: 「問題が発生する原因（仕組みの解説）」「誰でも自宅でできる対策・改善手順（ステップバイステップ）」「プロのクリーニングや買い替えを検討する判断基準」に沿った、実用的で詳しい構成にしてください。\n"
            "4. まとめとして読者が次に取るべき具体的な行動を明確にして締めくくってください。"
        )

    draft_prompt = (
        f"{role_description}\n\n"
        f"【執筆上の絶対ルール】\n"
        f"- 本文は必ず【2,000文字程度】の詳しくてボリュームのあるものにしてください。\n"
        f"- 『いかがでしたか？』『〜について調べてみました！』『今後の活躍に期待ですね！』などの安易なトレンドブログ構文・お決まり文句は一切使用禁止です。\n"
        f"- 記事本文は、WordPressのブロックエディタに直接貼り付けられる【HTML形式】で記述してください。\n"
        f"  (h2, h3, p, ul, ol, li, strong タグを使用。html, head, body などの外枠タグは含めないでください)\n"
        f"- SEOキーワード「{keyword}」をタイトルと見出し（特に最初のH2）に自然に含めてください。\n\n"
        f"【指示】\n"
        f"キーワード「{keyword}」と、以下の【提供されたWeb検索データ】を元に、上記ルールを厳格に守ってブログの「ドラフト（草案）記事」を生成してください。\n"
        f"出力は以下のJSONキーを持つ有効なJSON文字列のみを返却してください：\n"
        f"1. \"title\": 記事タイトル\n"
        f"2. \"content\": ドラフト本文のHTMLコード\n"
        f"3. \"meta_description\": 検索エンジン向けのディスクリプション（100〜120文字）\n"
        f"4. \"tags\": 記事に関連するタグ配列（3〜5個）\n\n"
        f"【提供されたWeb検索データ】:\n"
        f"{research_text}"
    )

    print(f"ステップ1: ドラフト生成を開始します (目標: 2000文字)")
    try:
        draft_response = model.generate_content(
            draft_prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        draft_article = clean_and_parse_json(draft_response.text)
        print(f"ドラフトの生成に成功しました (文字数: {len(draft_article.get('content', ''))}文字)")
    except Exception as e:
        print(f"ドラフト生成中にエラーが発生しました: {e}")
        if 'draft_response' in locals():
            print(f"生レスポンス: {draft_response.text[:300]}...")
        return {
            "title": f"【エラー】{keyword}に関する自動執筆に失敗しました",
            "content": f"<h2>自動生成エラー</h2><p>ドラフト生成エラー: {e}</p>",
            "meta_description": "エラーが発生しました。",
            "tags": ["エラー"]
        }

    # --------------------------------------------------
    # ステップ 2: ファクトチェック＆誹謗中傷レビュー（壁打ち）
    # --------------------------------------------------
    print("ステップ2: AIファクトチェック＆校正（壁打ちプロセス）を開始します...")
    
    fact_check_prompt = (
        "あなたはプロのファクトチェッカー（校閲部・編集長）です。\n"
        "先ほど執筆された【生成されたブログ記事案】を精査し、以下のチェック項目に沿って厳重に修正・校正を行ってください。\n\n"
        "【チェック項目】\n"
        "1. 記事の中に、事実に基づかない『虚偽の内容』や『AIの幻覚によるでっち上げ』がないか。\n"
        "   - 提供された【Web検索データ】に存在しない経歴や事実を、想像で勝手に創作して断定的に書くことは厳禁です。\n"
        "   - 検索データに書いていない事実は「不確かな噂」として扱うか、記述自体を削除してください。\n"
        "2. 特定の個人に対する『誹謗中傷』『侮辱』『名誉毀損』『プライバシー侵害』につながる表現がないか。\n"
        "   - ネガティブな噂や批判的な意見を一方的に事実として書くのを避け、中立的かつ客観的なトーンを維持してください。\n"
        "3. ブログとしてのクオリティが【2,000文字程度】の十分なボリュームを維持しているか。\n"
        "   - ファクトチェックを行いつつ、詳細な背景や経歴を丁寧に加筆して、目標文字数に達するよう文章量を整えてください。\n"
        "4. 『いかがでしたか？』などの安易な定型表現が残っていないか。\n\n"
        "【指示】\n"
        "チェック項目に抵触する箇所を見つけた場合は、その記述を『削除』または『完全に事実に基づいた客観的かつ安全な表現』へ書き換えてください。\n"
        "校正後の結果は、元のJSONフォーマットと同じ形で、有効なJSON文字列のみで返却してください。\n\n"
        f"【提供されたWeb検索データ】:\n{research_text}\n\n"
        f"【生成されたブログ記事案】:\n{json.dumps(draft_article, ensure_ascii=False)}"
    )

    try:
        final_response = model.generate_content(
            fact_check_prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        final_article = clean_and_parse_json(final_response.text)
        print(f"ファクトチェック＆校正が完了しました (最終文字数: {len(final_article.get('content', ''))}文字)")
        return final_article
    except Exception as e:
        print(f"ファクトチェック中にエラーが発生しました: {e}")
        if 'final_response' in locals():
            print(f"生レスポンス (校正): {final_response.text[:300]}...")
        # エラー時はドラフト版をそのまま返す
        return draft_article

if __name__ == "__main__":
    # テスト
    import os
    api_key = os.environ.get("GEMINI_API_KEY", "DUMMY_KEY")
    if api_key != "DUMMY_KEY":
        dummy_research = [{"title": "テスト", "url": "http://test.com", "snippet": "テスト用スニペット"}]
        res = generate_article("trend", "テスト人物", dummy_research, api_key)
        print(res.get("title"))
