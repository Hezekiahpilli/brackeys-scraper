#!/usr/bin/env python3
"""
Brackeys-13 Selenium Scraper - FIXED VERSION
Clicks "More information" to expand tags section
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import time
import re
import csv
from typing import Dict, List, Set

class BrackeysSeleniumScraperFixed:
    def __init__(self, headless: bool = False):
        """Initialize Selenium scraper."""
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        
        self.driver = webdriver.Chrome(options=chrome_options)
        self.driver.set_page_load_timeout(60)
        self.all_games = []
        self.seen_game_urls = set()
        
    def scroll_and_load_all_games(self, target_count: int = 2168, max_scrolls: int = 100):
        """Scroll and collect all game URLs."""
        url = "https://itch.io/jam/brackeys-13/entries"
        print(f"Loading: {url}")
        print(f"Target: {target_count} games\n")
        
        self.driver.get(url)
        time.sleep(3)
        
        last_count = 0
        no_new_games_count = 0
        scroll_count = 0
        
        while scroll_count < max_scrolls:
            scroll_count += 1
            
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            current_games = self._extract_games_from_html(soup)
            current_count = len(self.all_games)
            
            print(f"Scroll {scroll_count}: Found {current_count} unique games (+{current_count - last_count} new)")
            
            if current_count == last_count:
                no_new_games_count += 1
                if no_new_games_count >= 3:
                    print("\nNo new games after 3 scrolls, stopping")
                    break
            else:
                no_new_games_count = 0
            
            last_count = current_count
            
            if current_count >= target_count:
                print(f"\nReached target of {target_count} games!")
                break
            
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            
            try:
                load_more = self.driver.find_element(By.CLASS_NAME, "load_more_btn")
                if load_more.is_displayed():
                    load_more.click()
                    print("  -> Clicked 'Load more' button")
                    time.sleep(2)
            except:
                pass
        
        print(f"\nFinal count: {len(self.all_games)} unique games")
        return self.all_games
    
    def _extract_games_from_html(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract game data from BeautifulSoup object."""
        grid = soup.find('div', class_='index_game_grid_widget')
        if not grid:
            return []
        
        cells = grid.find_all('div', class_='game_cell')
        
        for cell in cells:
            try:
                title_link = cell.find('a', class_='title')
                if not title_link or not title_link.get('href'):
                    continue
                
                game_url = title_link['href']
                
                if game_url in self.seen_game_urls:
                    continue
                
                self.seen_game_urls.add(game_url)
                
                game_title = title_link.get_text(strip=True)
                
                dev_link = cell.find('a', class_='user_link')
                developer = ""
                developer_url = ""
                if dev_link:
                    developer = dev_link.get_text(strip=True)
                    developer_url = dev_link.get('href', '')
                
                game_data = {
                    'title': game_title,
                    'game_url': game_url,
                    'developer': developer,
                    'developer_url': developer_url
                }
                
                self.all_games.append(game_data)
                
            except Exception as e:
                continue
        
        return self.all_games
    
    def process_games_for_3d(self):
        """Process all collected games to find 3D ones."""
        print(f"\n{'='*70}")
        print(f"Processing {len(self.all_games)} games for 3D detection...")
        print(f"{'='*70}\n")
        
        three_d_games = []
        
        for i, game in enumerate(self.all_games, 1):
            print(f"[{i}/{len(self.all_games)}] {game['title']}")
            
            tags = self._get_tags_from_game_page(game['game_url'])
            game['tags'] = tags
            
            if not tags:
                print(f"  WARNING: No tags found")
                game['has_3d'] = False
                game['contacts'] = {}
                game['source_urls'] = []
                continue
            
            print(f"  TAGS: {', '.join(tags[:5])}{'...' if len(tags) > 5 else ''}")
            
            has_3d = '3D' in tags or '3d' in tags
            game['has_3d'] = has_3d
            
            if has_3d:
                print(f"  3D GAME! Extracting contacts...")
                contacts, sources = self._extract_contacts(game['developer_url'])
                game['contacts'] = contacts
                game['source_urls'] = sources
                
                primary = self._get_primary_contact(contacts)
                print(f"  PRIMARY: {primary if primary else 'None'}")
                
                three_d_games.append(game)
            else:
                print(f"  Not 3D")
                game['contacts'] = {}
                game['source_urls'] = []
            
            time.sleep(0.7)
        
        print(f"\nFound {len(three_d_games)} 3D games out of {len(self.all_games)} total")
        return three_d_games
    
    def _get_tags_from_game_page(self, game_url: str) -> List[str]:
        """Get tags from game page by clicking More information."""
        try:
            # Check if we got a rate URL instead of game URL
            if '/rate/' in game_url:
                print(f"    Rate URL detected, finding game page...")
                # Ensure absolute URL for rate pages
                if game_url.startswith('/'):
                    game_url = f'https://itch.io{game_url}'
                self.driver.get(game_url)
                time.sleep(2)
                
                try:
                    game_link = self.driver.find_element(By.LINK_TEXT, "View game page")
                    game_url = game_link.get_attribute('href')
                    print(f"    -> Game page: {game_url}")
                except:
                    print(f"    ERROR: Could not find game page link")
                    return []
            
            # Ensure absolute URL for game pages
            if game_url.startswith('/'):
                game_url = f'https://itch.io{game_url}'
            self.driver.get(game_url)
            time.sleep(2.0)
            
            # Check for anti-bot page
            if 'unblock' in self.driver.title.lower():
                print(f"    BLOCKED! Waiting 60 seconds...")
                time.sleep(60)
                self.driver.get(game_url)
                time.sleep(3.0)
            
            # CRITICAL FIX: Click "More information" to expand tags
            try:
                more_info = self.driver.find_element(By.LINK_TEXT, "More information")
                self.driver.execute_script("arguments[0].scrollIntoView(true);", more_info)
                time.sleep(0.5)
                more_info.click()
                time.sleep(1.0)
                print(f"    -> Expanded 'More information'")
            except Exception as e:
                print(f"    WARNING: Could not click 'More information': {str(e)[:50]}")
            
            # Now extract tags from expanded section
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            tags = []
            
            # Method 1: Look for Tags row in table
            rows = soup.find_all('tr')
            for row in rows:
                cells = row.find_all('td')
                if len(cells) >= 2:
                    if cells[0].get_text(strip=True) == 'Tags':
                        tag_links = cells[1].find_all('a')
                        for link in tag_links:
                            tag_text = link.get_text(strip=True)
                            if tag_text and tag_text not in tags:
                                tags.append(tag_text)
                        if tags:
                            return tags
            
            # Method 2: Look for tag links
            if not tags:
                tag_links = soup.find_all('a', href=re.compile(r'/games/tag-'))
                for link in tag_links:
                    tag_text = link.get_text(strip=True)
                    if tag_text and tag_text not in tags and len(tag_text) < 50:
                        tags.append(tag_text)
            
            return tags
            
        except Exception as e:
            print(f"    ERROR: {str(e)[:50]}")
            return []
    
    def _extract_contacts(self, developer_url: str) -> tuple:
        """Extract contacts from developer page."""
        contacts = {
            'email': '', 'website': '', 'twitter': '', 
            'discord': '', 'linkedin': '', 'bluesky': ''
        }
        source_urls = []
        
        if not developer_url:
            return contacts, source_urls
        
        try:
            # Ensure absolute developer url
            if developer_url.startswith('/'):
                developer_url = f'https://itch.io{developer_url}'
            self.driver.get(developer_url)
            time.sleep(1.5)
            
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            page_text = soup.get_text()
            
            emails = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', page_text)
            valid_emails = [e for e in emails if not any(x in e.lower() 
                for x in ['noreply', 'example', 'test', 'spam', '@itch.io'])]
            if valid_emails:
                contacts['email'] = valid_emails[0]
                source_urls.append(developer_url)
            
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                
                if not contacts['twitter'] and ('twitter.com' in href or 'x.com' in href):
                    contacts['twitter'] = href
                    if href not in source_urls:
                        source_urls.append(href)
                elif not contacts['discord'] and 'discord' in href.lower():
                    contacts['discord'] = href
                    if href not in source_urls:
                        source_urls.append(href)
                elif not contacts['linkedin'] and 'linkedin.com' in href:
                    contacts['linkedin'] = href
                    if href not in source_urls:
                        source_urls.append(href)
                elif not contacts['bluesky'] and 'bsky.app' in href:
                    contacts['bluesky'] = href
                    if href not in source_urls:
                        source_urls.append(href)
                elif (not contacts['website'] and href.startswith('http') and
                      not any(x in href.lower() for x in ['itch.io', 'twitter', 'discord', 'linkedin'])):
                    contacts['website'] = href
                    if href not in source_urls:
                        source_urls.append(href)
        except Exception as e:
            pass
        
        return contacts, source_urls
    
    def _get_primary_contact(self, contacts: Dict) -> str:
        """Get primary contact."""
        if contacts.get('email'):
            return contacts['email']
        elif contacts.get('website'):
            return contacts['website']
        elif contacts.get('twitter'):
            return contacts['twitter']
        elif contacts.get('discord'):
            return contacts['discord']
        elif contacts.get('linkedin'):
            return contacts['linkedin']
        elif contacts.get('bluesky'):
            return contacts['bluesky']
        return ""
    
    def save_to_csv(self, filename: str = 'brackeys_fixed.csv', three_d_only: bool = False):
        """Save results to CSV."""
        games_to_save = self.all_games
        if three_d_only:
            games_to_save = [g for g in self.all_games if g.get('has_3d')]
        
        fieldnames = [
            'Studio Name', 'Game Title', 'Itch URL', 'Tags', 
            'Has 3D Tag', 'Primary Contact', 'Additional Contacts', 'Source URLs'
        ]
        
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for game in games_to_save:
                contacts = game.get('contacts', {})
                primary = self._get_primary_contact(contacts)
                
                additional = []
                for key in ['email', 'website', 'twitter', 'discord', 'linkedin', 'bluesky']:
                    value = contacts.get(key, '')
                    if value and value != primary:
                        additional.append(value)
                
                row = {
                    'Studio Name': game['developer'],
                    'Game Title': game['title'],
                    'Itch URL': game['game_url'],
                    'Tags': ', '.join(game.get('tags', [])),
                    'Has 3D Tag': 'YES' if game.get('has_3d') else 'NO',
                    'Primary Contact': primary,
                    'Additional Contacts': '; '.join(additional),
                    'Source URLs': '; '.join(game.get('source_urls', []))
                }
                writer.writerow(row)
        
        print(f"\nSaved {len(games_to_save)} games to {filename}")
        
        total_3d = sum(1 for g in self.all_games if g.get('has_3d'))
        with_contacts = sum(1 for g in games_to_save if self._get_primary_contact(g.get('contacts', {})))
        
        print(f"\nFinal Statistics:")
        print(f"   Total games: {len(self.all_games)}")
        print(f"   3D games: {total_3d}")
        if three_d_only:
            print(f"   3D with contacts: {with_contacts}/{len(games_to_save)}")
    
    def close(self):
        """Close browser."""
        self.driver.quit()


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Brackeys-13 Selenium Scraper - FIXED')
    parser.add_argument('--target', type=int, default=2168, help='Target number of games')
    parser.add_argument('--output', default='brackeys_fixed.csv', help='Output CSV')
    parser.add_argument('--3d-only', action='store_true', help='Save only 3D games')
    parser.add_argument('--headless', action='store_true', help='Run browser in headless mode')
    parser.add_argument('--collect-only', action='store_true', help='Only collect URLs, skip processing')
    
    args = parser.parse_args()
    
    scraper = BrackeysSeleniumScraperFixed(headless=args.headless)
    
    try:
        print("="*70)
        print("BRACKEYS-13 SELENIUM SCRAPER - FIXED VERSION")
        print("Clicks 'More information' to expand tags")
        print("="*70)
        print()
        
        scraper.scroll_and_load_all_games(target_count=args.target)
        
        if not args.collect_only:
            scraper.process_games_for_3d()
        
        scraper.save_to_csv(args.output, three_d_only=args.__dict__.get('3d_only', False))
        
        print()
        print("="*70)
        print("SCRAPING COMPLETE!")
        print("="*70)
        
    finally:
        scraper.close()


if __name__ == "__main__":
    main()
