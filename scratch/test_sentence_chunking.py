import requests
import re
import xml.etree.ElementTree as ET

url = 'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/d053fee4-b797-4a82-8865-0b4d08b14990.xml'
res = requests.get(url, timeout=15)
root = ET.fromstring(res.content)
ns = {'hl7': 'urn:hl7-org:v3'}
sections = root.findall('.//hl7:section', ns)

def split_into_chunks_sentences(text, max_words=260, overlap_words=50):
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]
    if not sentences:
        return []
    
    chunks = []
    curr_chunk = []
    curr_word_count = 0
    
    for s in sentences:
        s_words = len(s.split())
        if curr_word_count + s_words > max_words and curr_chunk:
            chunks.append(" ".join(curr_chunk))
            last_s = curr_chunk[-1]
            if len(last_s.split()) <= overlap_words:
                curr_chunk = [last_s, s]
                curr_word_count = len(last_s.split()) + s_words
            else:
                curr_chunk = [s]
                curr_word_count = s_words
        else:
            curr_chunk.append(s)
            curr_word_count += s_words
            
    if curr_chunk:
        chunks.append(" ".join(curr_chunk))
        
    return chunks

# Test on Section 7
for sec in sections:
    c = sec.find('hl7:code', ns)
    if c is not None and c.get('code') == '34073-7':
        clean_txt = ' '.join(''.join(sec.itertext()).split())
        chunks = split_into_chunks_sentences(clean_txt)
        print(f"Total sentence-based chunks: {len(chunks)}")
        for idx, ch in enumerate(chunks):
            print(f"\nChunk #{idx} ({len(ch.split())} words):")
            print(ch[:150] + "...")
            if "clarithromycin" in ch.lower():
                print("   *** CONTAINS CLARITHROMYCIN! Full chunk:")
                print(ch)
