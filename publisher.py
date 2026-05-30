import requests
from requests.auth import HTTPBasicAuth
import tempfile
import os
import urllib.parse
from datetime import datetime, timedelta

def resolve_or_create_tags(site_url, username, app_password, tag_names):
    """
    WordPressのタグ名配列を受け取り、それぞれタグIDに変換します。
    存在しないタグは自動的に新規作成してIDを取得します。
    """
    if not tag_names:
        return []
        
    tag_ids = []
    auth = HTTPBasicAuth(username, app_password)
    
    for tag_name in tag_names:
        tag_name = tag_name.strip()
        if not tag_name:
            continue
            
        search_url = f"{site_url}/index.php"
        params = {
            "rest_route": "/wp/v2/tags",
            "search": tag_name
        }
        
        try:
            response = requests.get(search_url, params=params, auth=auth, timeout=10)
            existing_tags = response.json()
            
            found_id = None
            if isinstance(existing_tags, list):
                for tag in existing_tags:
                    if tag["name"].lower() == tag_name.lower():
                        found_id = tag["id"]
                        break
                    
            if found_id:
                tag_ids.append(found_id)
                continue
                
            create_url = f"{site_url}/index.php?rest_route=/wp/v2/tags"
            payload = {"name": tag_name}
            create_res = requests.post(create_url, json=payload, auth=auth, timeout=10)
            
            if create_res.status_code == 201:
                new_tag = create_res.json()
                tag_ids.append(new_tag["id"])
                print(f"新規タグを作成しました: {tag_name} (ID: {new_tag['id']})")
            else:
                print(f"タグの新規作成に失敗しました: {tag_name} (ステータス: {create_res.status_code})")
                
        except Exception as e:
            print(f"タグの解決中に例外エラーが発生しました ({tag_name}): {e}")
            
    return tag_ids

def resolve_or_create_category(site_url, username, app_password, category_name):
    """
    指定されたカテゴリー名を取得、存在しない場合は自動的に新規作成してカテゴリーIDを返します。
    """
    if not category_name:
        return []
        
    auth = HTTPBasicAuth(username, app_password)
    search_url = f"{site_url}/index.php"
    params = {
        "rest_route": "/wp/v2/categories",
        "search": category_name
    }
    
    try:
        response = requests.get(search_url, params=params, auth=auth, timeout=10)
        categories = response.json()
        
        found_id = None
        if isinstance(categories, list):
            for cat in categories:
                if cat["name"].lower() == category_name.lower():
                    found_id = cat["id"]
                    break
                    
        if found_id:
            return [found_id]
            
        create_url = f"{site_url}/index.php?rest_route=/wp/v2/categories"
        payload = {"name": category_name}
        create_res = requests.post(create_url, json=payload, auth=auth, timeout=10)
        
        if create_res.status_code == 201:
            new_cat = create_res.json()
            print(f"新規カテゴリーを作成しました: {category_name} (ID: {new_cat['id']})")
            return [new_cat["id"]]
        else:
            print(f"カテゴリー作成に失敗しました: {category_name} (ステータス: {create_res.status_code})")
            
    except Exception as e:
        print(f"カテゴリーの解決中に例外エラーが発生しました ({category_name}): {e}")
        
    return []

def get_next_schedule_date(site_config):
    """
    WordPressの最新投稿（公開済みまたは予約済み）の日時を取得し、
    その次の日の昼12:00の予約日時を自動計算して返します。
    """
    site_url = site_config["url"].rstrip('/')
    username = site_config["username"]
    app_password = site_config["app_password"]
    auth = HTTPBasicAuth(username, app_password)
    
    api_url = f"{site_url}/index.php"
    params = {
        "rest_route": "/wp/v2/posts",
        "status": "publish,future",
        "orderby": "date",
        "order": "desc",
        "per_page": 1
    }
    
    now = datetime.now()
    default_schedule = (now + timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0)
    
    try:
        response = requests.get(api_url, params=params, auth=auth, timeout=10)
        posts = response.json()
        
        if isinstance(posts, list) and len(posts) > 0:
            latest_post_date_str = posts[0]["date"]
            latest_date = datetime.strptime(latest_post_date_str, "%Y-%m-%dT%H:%M:%S")
            
            next_date = (latest_date + timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0)
            
            if next_date < now:
                return default_schedule.strftime("%Y-%m-%d %H:%M:%S")
            return next_date.strftime("%Y-%m-%d %H:%M:%S")
            
    except Exception as e:
        print(f"最新投稿日時の取得に失敗しました (デフォルト設定を使用します): {e}")
        
    return default_schedule.strftime("%Y-%m-%d %H:%M:%S")

def get_loremflickr_url(keyword, style_genre):
    """
    キーワードとサイトタイプに基づいた、LoremFlickr画像URLを生成して返します。
    """
    if style_genre == "trend":
        search_term = "abstract,gradient"
    else:
        search_term = "interior,technology"
        if "エアコン" in keyword:
            search_term = "airconditioner,appliance"
        elif "掃除" in keyword or "クリーニング" in keyword:
            search_term = "clean,house"
        elif "電気代" in keyword or "節約" in keyword:
            search_term = "money,home"
    return f"https://loremflickr.com/1200/630/{urllib.parse.quote(search_term)}"

def download_and_upload_featured_image(site_config, keyword, style_genre="trend"):
    """
    画像をダウンロードし、WordPressのメディアライブラリにアップロードします。
    WAFなどのセキュリティ制限により失敗した場合は None を返します。
    """
    site_url = site_config["url"].rstrip('/')
    username = site_config["username"]
    app_password = site_config["app_password"]
    auth = HTTPBasicAuth(username, app_password)
    
    image_url = get_loremflickr_url(keyword, style_genre)
    print(f"アイキャッチ画像用のフリー写真をダウンロード中 ({style_genre}): {image_url}")
    
    try:
        img_res = requests.get(image_url, timeout=15)
        if img_res.status_code == 200:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp_file:
                tmp_file.write(img_res.content)
                tmp_path = tmp_file.name
                
            print(f"画像をWordPressメディアへアップロード中...")
            media_url = f"{site_url}/index.php?rest_route=/wp/v2/media"
            headers = {
                "Content-Disposition": f"attachment; filename=eyecatch_{int(datetime.now().timestamp())}.jpg",
                "Content-Type": "image/jpeg"
            }
            
            with open(tmp_path, "rb") as img_file:
                media_res = requests.post(media_url, headers=headers, data=img_file, auth=auth, timeout=20)
                
            os.unlink(tmp_path)
            
            if media_res.status_code == 201:
                media_data = media_res.json()
                print(f"画像のアップロードに成功！ メディアID: {media_data['id']}")
                return media_data['id']
            else:
                print(f"メディアアップロード拒否 (WAF等によるブロックの可能性があります): コード {media_res.status_code}")
        else:
            print(f"画像のダウンロードに失敗しました (ステータス: {img_res.status_code})")
    except Exception as e:
        print(f"アイキャッチ画像の処理中に例外エラーが発生しました: {e}")
        
    return None

def publish_to_wordpress(site_config, title, content, meta_description, tag_names, status="draft", schedule_date=None):
    """
    作成したブログ記事をWordPress REST API経由で投稿します。
    """
    site_url = site_config["url"]
    username = site_config["username"]
    app_password = site_config["app_password"]
    
    print(f"WordPressへ投稿処理を開始します: {site_url} ({status})")
    
    site_url = site_url.rstrip('/')
    post_url = f"{site_url}/index.php?rest_route=/wp/v2/posts"
    auth = HTTPBasicAuth(username, app_password)
    
    # 1. タグIDの解決
    tag_ids = resolve_or_create_tags(site_url, username, app_password, tag_names)
    
    # 2. カテゴリーIDの解決
    category_name = site_config.get("category_name", "")
    category_ids = resolve_or_create_category(site_url, username, app_password, category_name)
    
    # 3. アイキャッチ画像のダウンロードと登録
    style_genre = site_config.get("type", "trend")
    featured_media_id = download_and_upload_featured_image(site_config, title, style_genre)
    
    # 【セキュリティ対策/WAF回避】
    # 画像のバイナリアップロードがWAF(SiteGuardなど)でブロックされた場合、
    # 記事の先頭に直接画像リンク（<img>）を埋め込むことで、設定変更なしで記事に画像を表示させます。
    if not featured_media_id:
        print("⚠️ 画像のアップロードが拒否されたため、WAF回避策として記事の冒頭に画像をHTML埋め込みします。")
        fallback_img_url = get_loremflickr_url(title, style_genre)
        img_html = f'<p><img src="{fallback_img_url}" alt="{title}" class="aligncenter size-full featured-image" style="width:100%; max-width:800px; height:auto; display:block; margin:0 auto 20px auto; border-radius:8px;" /></p>\n'
        content = img_html + content
    
    # 投稿データ作成
    payload = {
        "title": title,
        "content": content,
        "excerpt": meta_description,
        "status": status,
        "tags": tag_ids
    }
    
    if category_ids:
        payload["categories"] = category_ids
        
    if featured_media_id:
        payload["featured_media"] = featured_media_id
    
    # 予約投稿の日時設定
    if status == "future" and schedule_date:
        formatted_date = schedule_date.replace(" ", "T")
        payload["date"] = formatted_date
        print(f"投稿予約日時を設定しました: {formatted_date}")
        
    try:
        response = requests.post(post_url, json=payload, auth=auth, timeout=15)
        
        if response.status_code in [200, 201]:
            post_data = response.json()
            print(f"WordPressへの投稿に成功しました！")
            print(f"記事ID: {post_data['id']}")
            print(f"記事リンク: {post_data['link']}")
            return {
                "success": True,
                "post_id": post_data["id"],
                "link": post_data["link"]
            }
        else:
            print(f"投稿エラーが発生しました。ステータスコード: {response.status_code}")
            print(f"エラーレスポンス: {response.text}")
            return {
                "success": False,
                "error": response.text
            }
    except Exception as e:
        print(f"WordPress投稿中に例外が発生しました: {e}")
        return {
            "success": False,
            "error": str(e)
        }
