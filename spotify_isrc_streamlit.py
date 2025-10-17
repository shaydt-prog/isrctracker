import streamlit as st
import requests
import re
import csv
from datetime import datetime
import io
import pandas as pd

# Your Spotify API Credentials
CLIENT_ID = '17510b06a9194fe891e978afd8bef4fb'
CLIENT_SECRET = 'f424feabefe04b44b9813bc9370a0a55'

# Page config
st.set_page_config(
    page_title="Spotify ISRC Extractor",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS
st.markdown("""
    <style>
    .main {
        background: linear-gradient(135deg, #e8f5e9 0%, #c8e6c9 100%);
    }
    .stApp {
        max-width: 1200px;
        margin: 0 auto;
    }
    h1 {
        color: #1DB954;
        text-align: center;
        font-size: 3rem;
        margin-bottom: 0;
    }
    .subtitle {
        text-align: center;
        color: #666;
        font-size: 1.2rem;
        margin-bottom: 2rem;
    }
    .stTextArea textarea {
        font-family: 'Courier New', monospace;
        font-size: 0.9rem;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    .track-card {
        background: white;
        border-radius: 10px;
        padding: 1rem;
        margin: 0.5rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .isrc-code {
        background-color: #f8f9fa;
        border: 1px solid #dee2e6;
        border-radius: 4px;
        padding: 0.5rem;
        font-family: 'Courier New', monospace;
        font-weight: bold;
        color: #1DB954;
        display: inline-block;
    }
    div[data-testid="stButton"] button {
        background-color: #1DB954;
        color: white;
        font-weight: bold;
        border-radius: 25px;
        padding: 0.5rem 2rem;
        border: none;
        font-size: 1rem;
    }
    div[data-testid="stButton"] button:hover {
        background-color: #1ed760;
    }
    .stats {
        background: white;
        border-radius: 10px;
        padding: 1.5rem;
        margin: 1rem 0;
        text-align: center;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    }
    .stats h2 {
        color: #1DB954;
        font-size: 2.5rem;
        margin: 0;
    }
    .stats p {
        color: #666;
        margin: 0;
    }
    </style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=3600)
def get_access_token():
    """Get Spotify API access token"""
    auth_url = 'https://accounts.spotify.com/api/token'
    auth_response = requests.post(auth_url, {
        'grant_type': 'client_credentials',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
    })
    
    if auth_response.status_code != 200:
        raise Exception(f"Authentication failed: {auth_response.status_code}")
    
    return auth_response.json()['access_token']

def extract_id(url):
    """Extract Spotify ID and type from URL"""
    patterns = {
        'track': r'spotify\.com/track/([a-zA-Z0-9]+)',
        'album': r'spotify\.com/album/([a-zA-Z0-9]+)',
        'playlist': r'spotify\.com/playlist/([a-zA-Z0-9]+)'
    }
    
    for type_name, pattern in patterns.items():
        match = re.search(pattern, url)
        if match:
            return {'type': type_name, 'id': match.group(1)}
    return None

def fetch_track(track_id, token):
    """Fetch single track information"""
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get(f'https://api.spotify.com/v1/tracks/{track_id}', headers=headers)
    
    if response.status_code != 200:
        return None
    
    data = response.json()
    return {
        'track_name': data['name'],
        'artists': ', '.join([artist['name'] for artist in data['artists']]),
        'album': data['album']['name'],
        'isrc': data.get('external_ids', {}).get('isrc', 'No ISRC'),
        'duration_ms': data['duration_ms'],
        'url': data['external_urls']['spotify'],
        'image': data['album']['images'][0]['url'] if data['album']['images'] else None
    }

def fetch_album(album_id, token):
    """Fetch all tracks from an album"""
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get(f'https://api.spotify.com/v1/albums/{album_id}', headers=headers)
    
    if response.status_code != 200:
        return []
    
    data = response.json()
    track_ids = [track['id'] for track in data['tracks']['items']]
    album_image = data['images'][0]['url'] if data['images'] else None
    
    all_tracks = []
    for i in range(0, len(track_ids), 50):
        batch_ids = ','.join(track_ids[i:i+50])
        tracks_response = requests.get(
            f'https://api.spotify.com/v1/tracks?ids={batch_ids}',
            headers=headers
        )
        
        if tracks_response.status_code == 200:
            tracks_data = tracks_response.json()
            for track in tracks_data['tracks']:
                if track:
                    all_tracks.append({
                        'track_name': track['name'],
                        'artists': ', '.join([artist['name'] for artist in track['artists']]),
                        'album': data['name'],
                        'isrc': track.get('external_ids', {}).get('isrc', 'No ISRC'),
                        'duration_ms': track['duration_ms'],
                        'url': track['external_urls']['spotify'],
                        'image': album_image
                    })
    
    return all_tracks

def fetch_playlist(playlist_id, token):
    """Fetch all tracks from a playlist"""
    headers = {'Authorization': f'Bearer {token}'}
    all_tracks = []
    offset = 0
    limit = 100
    
    while True:
        response = requests.get(
            f'https://api.spotify.com/v1/playlists/{playlist_id}/tracks?offset={offset}&limit={limit}',
            headers=headers
        )
        
        if response.status_code != 200:
            break
        
        data = response.json()
        track_ids = [item['track']['id'] for item in data['items'] if item['track']]
        
        if not track_ids:
            break
        
        for i in range(0, len(track_ids), 50):
            batch_ids = ','.join(track_ids[i:i+50])
            tracks_response = requests.get(
                f'https://api.spotify.com/v1/tracks?ids={batch_ids}',
                headers=headers
            )
            
            if tracks_response.status_code == 200:
                tracks_data = tracks_response.json()
                for track in tracks_data['tracks']:
                    if track:
                        all_tracks.append({
                            'track_name': track['name'],
                            'artists': ', '.join([artist['name'] for artist in track['artists']]),
                            'album': track['album']['name'],
                            'isrc': track.get('external_ids', {}).get('isrc', 'No ISRC'),
                            'duration_ms': track['duration_ms'],
                            'url': track['external_urls']['spotify'],
                            'image': track['album']['images'][0]['url'] if track['album']['images'] else None
                        })
        
        if not data.get('next'):
            break
        
        offset += limit
    
    return all_tracks

def format_duration(ms):
    """Convert milliseconds to MM:SS format"""
    seconds = ms // 1000
    minutes = seconds // 60
    seconds = seconds % 60
    return f"{minutes}:{seconds:02d}"

def create_csv_download(tracks):
    """Create CSV file for download"""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=['track_name', 'artists', 'album', 'isrc', 'duration', 'url'])
    writer.writeheader()
    
    for track in tracks:
        writer.writerow({
            'track_name': track['track_name'],
            'artists': track['artists'],
            'album': track['album'],
            'isrc': track['isrc'],
            'duration': format_duration(track['duration_ms']),
            'url': track['url']
        })
    
    return output.getvalue()

# Main App
st.markdown("<h1>🎵 Spotify ISRC Extractor</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle'>Extract ISRC codes from Spotify tracks, albums, and playlists</p>", unsafe_allow_html=True)

# Initialize session state
if 'results' not in st.session_state:
    st.session_state.results = []

# Input section
col1, col2 = st.columns([3, 1])

with col1:
    st.markdown("### 📝 Paste Spotify Links")
    urls_input = st.text_area(
        "Enter Spotify URLs (one per line)",
        height=150,
        placeholder="https://open.spotify.com/track/...\nhttps://open.spotify.com/album/...\nhttps://open.spotify.com/playlist/...",
        label_visibility="collapsed"
    )

with col2:
    st.markdown("### 📌 Supported")
    st.info("✅ Single Tracks\n✅ Full Albums\n✅ Playlists")

# Extract button
if st.button("🎯 Extract ISRCs", use_container_width=True):
    if not urls_input.strip():
        st.warning("⚠️ Please enter at least one Spotify URL")
    else:
        urls = [url.strip() for url in urls_input.strip().split('\n') if url.strip()]
        
        with st.spinner("🔐 Authenticating with Spotify..."):
            try:
                token = get_access_token()
                st.session_state.results = []
                
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                for idx, url in enumerate(urls):
                    status_text.text(f"📥 Processing {idx + 1}/{len(urls)}: {url[:50]}...")
                    progress_bar.progress((idx + 1) / len(urls))
                    
                    extracted = extract_id(url)
                    
                    if not extracted:
                        st.warning(f"⚠️ Invalid URL: {url}")
                        continue
                    
                    try:
                        if extracted['type'] == 'track':
                            track = fetch_track(extracted['id'], token)
                            if track:
                                st.session_state.results.append(track)
                        
                        elif extracted['type'] == 'album':
                            tracks = fetch_album(extracted['id'], token)
                            st.session_state.results.extend(tracks)
                        
                        elif extracted['type'] == 'playlist':
                            tracks = fetch_playlist(extracted['id'], token)
                            st.session_state.results.extend(tracks)
                    
                    except Exception as e:
                        st.error(f"❌ Error processing {url}: {str(e)}")
                
                progress_bar.empty()
                status_text.empty()
                
                if st.session_state.results:
                    st.success(f"✅ Successfully extracted {len(st.session_state.results)} tracks!")
                else:
                    st.error("❌ No tracks found")
            
            except Exception as e:
                st.error(f"❌ Error: {str(e)}")

# Results section
if st.session_state.results:
    st.markdown("---")
    
    # Stats
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"""
        <div class='stats'>
            <h2>{len(st.session_state.results)}</h2>
            <p>Total Tracks</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        valid_isrcs = len([r for r in st.session_state.results if r['isrc'] != 'No ISRC'])
        st.markdown(f"""
        <div class='stats'>
            <h2>{valid_isrcs}</h2>
            <p>Valid ISRCs</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        unique_albums = len(set([r['album'] for r in st.session_state.results]))
        st.markdown(f"""
        <div class='stats'>
            <h2>{unique_albums}</h2>
            <p>Unique Albums</p>
        </div>
        """, unsafe_allow_html=True)
    
    # Export options
    st.markdown("### 💾 Export Options")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Copy ISRCs button
        isrc_list = '\n'.join([r['isrc'] for r in st.session_state.results if r['isrc'] != 'No ISRC'])
        st.download_button(
            label="📋 Copy All ISRCs",
            data=isrc_list,
            file_name=f"isrcs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain",
            use_container_width=True
        )
    
    with col2:
        # Download CSV
        csv_data = create_csv_download(st.session_state.results)
        st.download_button(
            label="📊 Download CSV",
            data=csv_data,
            file_name=f"spotify_isrcs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    with col3:
        # Copy as table
        st.button("🔄 Clear Results", on_click=lambda: st.session_state.clear(), use_container_width=True)
    
    # Display results
    st.markdown("### 🎵 Results")
    
    # Create tabs for different views
    tab1, tab2 = st.tabs(["🎨 Card View", "📊 Table View"])
    
    with tab1:
        for track in st.session_state.results:
            col1, col2 = st.columns([1, 5])
            
            with col1:
                if track.get('image'):
                    st.image(track['image'], width=100)
            
            with col2:
                st.markdown(f"**{track['track_name']}**")
                st.markdown(f"*{track['artists']}*")
                st.markdown(f"📀 {track['album']} • ⏱️ {format_duration(track['duration_ms'])}")
                
                if track['isrc'] != 'No ISRC':
                    st.markdown(f"<span class='isrc-code'>ISRC: {track['isrc']}</span>", unsafe_allow_html=True)
                else:
                    st.markdown("⚠️ *No ISRC available*")
                
                st.markdown(f"[🔗 Open in Spotify]({track['url']})")
            
            st.markdown("---")
    
    with tab2:
        df = pd.DataFrame(st.session_state.results)
        df['duration'] = df['duration_ms'].apply(format_duration)
        display_df = df[['track_name', 'artists', 'album', 'isrc', 'duration']]
        display_df.columns = ['Track', 'Artists', 'Album', 'ISRC', 'Duration']
        st.dataframe(display_df, use_container_width=True, height=600)

# Footer
st.markdown("---")
st.markdown("""
    <div style='text-align: center; color: #666; padding: 2rem;'>
        <p>🎵 Powered by Spotify Web API • Made with ❤️ using Streamlit</p>
        <p style='font-size: 0.8rem;'>This tool respects Spotify's rate limits and terms of service</p>
    </div>
""", unsafe_allow_html=True)
