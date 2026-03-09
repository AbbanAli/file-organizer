#!/usr/bin/env python3
import os
import shutil
import json
import pickle
import argparse
import sys
from pathlib import Path
from datetime import datetime


class FileOrganizer:
    def __init__(self, target_dir=None):
        self.target_dir = Path(target_dir) if target_dir else Path.home() / "Downloads"
        self.organized_count = 0
        self.undo_log = []
        
        self.categories = {
            'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.webp', '.ico', '.tiff', '.raw', '.heic'],
            'Documents': ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt', '.xls', '.xlsx', '.ppt', '.pptx', '.md', '.tex'],
            'Videos': ['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v', '.mpg', '.mpeg', '.3gp'],
            'Music': ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma', '.opus', '.aiff', '.wma'],
            'Archives': ['.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz', '.tgz', '.tar.gz', '.tar.bz2'],
            'Code': ['.py', '.js', '.html', '.css', '.java', '.cpp', '.c', '.h', '.php', '.rb', '.go', '.rs', '.ts', '.jsx', '.tsx', '.json', '.xml', '.yaml', '.yml', '.sql', '.sh', '.bat', '.ps1'],
            'Executables': ['.exe', '.msi', '.dmg', '.pkg', '.deb', '.rpm', '.AppImage'],
            'Data': ['.csv', '.db', '.sqlite', '.parquet', '.feather', '.h5', '.hdf5']
        }
        
        self.state_file = self.target_dir / ".organizer_state.pkl"
        self.json_log = self.target_dir / ".organizer_history.json"
    
    def organize(self, dry_run=False):
        mode = "🔍 PREVIEW" if dry_run else "🚀 ORGANIZING"
        print(f"\n{mode}: {self.target_dir}")
        
        if not self.target_dir.exists():
            print(f"❌ Directory not found: {self.target_dir}")
            return False
        
        self._load_state()
        
        if not dry_run:
            for category in list(self.categories.keys()) + ['Misc']:
                folder_path = self.target_dir / category
                folder_path.mkdir(exist_ok=True)
        
        files_to_move = []
        for file_path in self.target_dir.iterdir():
            if file_path.is_file():
                if file_path.name.startswith('.') or file_path.suffix == '.pkl':
                    continue
                
                category = self._get_category(file_path.suffix)
                files_to_move.append({
                    'source': file_path,
                    'category': category,
                    'original_name': file_path.name
                })
        
        if not files_to_move:
            print("📭 No files to organize")
            return True
        
        print(f"\n📦 Found {len(files_to_move)} files:")
        for item in files_to_move:
            icon = "📁" if item['category'] != 'Misc' else "📄"
            print(f"  {icon} {item['original_name']} → {item['category']}/")
        
        if dry_run:
            print(f"\n✨ Dry run complete. {len(files_to_move)} files would be organized.")
            print("Run without --dry-run to actually move files.")
            return True
        
        confirm = input(f"\n⚡ Move {len(files_to_move)} files? (y/n): ").lower().strip()
        if confirm != 'y':
            print("❌ Cancelled")
            return False
        
        print("\n📦 Moving files...")
        self.undo_log = []
        self.organized_count = 0
        
        for item in files_to_move:
            self._move_file(item)
        
        self._save_state()
        self._save_json_log()
        
        self._create_undo_helper()
        
        print(f"\n✅ Organized {self.organized_count} files!")
        
        print(f"\n" + "="*50)
        print("💡 TO UNDO:")
        print("   organizer.py -u")
        print("   python organizer.py --undo")
        print("   Double-click: UNDO_ORGANIZE.bat")
        print("="*50)
        
        return True
    
    def undo(self, count=None):
        print("\n⏮️  UNDO MODE")
        
        if not self._load_state():
            print("❌ No previous organization found!")
            print(f"   No state file at: {self.state_file}")
            return False
        
        if not self.undo_log:
            print("📭 Nothing to undo")
            return False
        
        to_undo = self.undo_log[-count:] if count else self.undo_log
        
        print(f"\n↩️  Restoring {len(to_undo)} files to original locations:")
        for op in to_undo:
            print(f"  ← {op['final_name']}")
        
        confirm = input(f"\n⚡ Restore {len(to_undo)} files? (y/n): ").lower().strip()
        if confirm != 'y':
            print("❌ Cancelled")
            return False
        
        restored = 0
        failed = 0
        
        for op in reversed(to_undo):
            try:
                source = Path(op['new_path'])
                dest = Path(op['original_path'])
                
                if not source.exists():
                    print(f"  ⚠️  Missing: {op['final_name']}")
                    failed += 1
                    continue
                
                dest.parent.mkdir(parents=True, exist_ok=True)
                
                shutil.move(str(source), str(dest))
                print(f"  ✓ Restored: {op['final_name']}")
                restored += 1
                
            except Exception as e:
                print(f"  ✗ Failed: {op['final_name']} - {e}")
                failed += 1
        
        if count:
            self.undo_log = self.undo_log[:-count]
        else:
            self.undo_log = []
        
        self._save_state()
        
        self._cleanup_empty_folders()
        
        if not self.undo_log:
            for helper in ['UNDO_ORGANIZE.bat', 'UNDO_ORGANIZE.sh', 'UNDO_INFO.txt']:
                try:
                    (self.target_dir / helper).unlink(missing_ok=True)
                except:
                    pass
        
        print(f"\n✅ UNDONE! {restored} restored, {failed} failed")
        return True
    
    def history(self):
        print("\n📜 ORGANIZATION HISTORY")
        
        if not self.json_log.exists():
            print("  No history found")
            return
        
        try:
            with open(self.json_log, 'r') as f:
                history = json.load(f)
            
            if isinstance(history, dict):
                history = [history]
            
            for i, entry in enumerate(reversed(history[-5:]), 1):
                print(f"\n  Run #{len(history)-i+1}: {entry.get('time', 'Unknown')}")
                print(f"    Files moved: {entry.get('count', 0)}")
                
                categories = {}
                for op in entry.get('operations', []):
                    cat = op.get('category', 'Unknown')
                    categories[cat] = categories.get(cat, 0) + 1
                
                for cat, count in sorted(categories.items()):
                    print(f"      • {cat}: {count}")
                    
        except Exception as e:
            print(f"  Error reading history: {e}")
    
    def reset(self):
        print("\n🚨 RESET MODE")
        
        if not self._load_state():
            print("❌ No state to reset")
            return False
        
        confirm = input("Type 'RESET' to confirm complete reset: ")
        if confirm != 'RESET':
            print("❌ Cancelled")
            return False
        
        success = self.undo(count=len(self.undo_log))
        
        if success:
            for f in [self.state_file, self.json_log]:
                try:
                    f.unlink(missing_ok=True)
                except:
                    pass
            print("🗑️  State files deleted")
        
        return success
    
    def _get_category(self, extension):
        ext_lower = extension.lower()
        for category, extensions in self.categories.items():
            if ext_lower in extensions:
                return category
        return 'Misc'
    
    def _move_file(self, item):
        source = item['source']
        category = item['category']
        original_name = item['original_name']
        
        dest_folder = self.target_dir / category
        dest = dest_folder / original_name
        
        counter = 1
        original_dest = dest
        while dest.exists():
            stem = Path(original_name).stem
            suffix = Path(original_name).suffix
            dest = dest_folder / f"{stem}_{counter:03d}{suffix}"
            counter += 1
        
        try:
            shutil.move(str(source), str(dest))
            
            self.undo_log.append({
                'timestamp': str(datetime.now()),
                'original_path': str(source),
                'new_path': str(dest),
                'category': category,
                'original_name': original_name,
                'final_name': dest.name
            })
            
            self.organized_count += 1
            action = "renamed" if dest.name != original_name else "moved"
            print(f"  ✓ {original_name} → {category}/{dest.name} ({action})")
            
        except Exception as e:
            print(f"  ✗ Error: {original_name} - {e}")
    
    def _cleanup_empty_folders(self):
        print("\n🧹 Cleaning up empty folders...")
        removed = 0
        
        for category in list(self.categories.keys()) + ['Misc']:
            folder = self.target_dir / category
            try:
                if folder.exists() and not any(folder.iterdir()):
                    folder.rmdir()
                    print(f"  🗑️  Removed: {category}/")
                    removed += 1
            except:
                pass
        
        if removed == 0:
            print("  (none found)")
    
    def _create_undo_helper(self):
        bat_file = self.target_dir / "UNDO_ORGANIZE.bat"
        with open(bat_file, 'w') as f:
            f.write('@echo off\n')
            f.write('echo.\n')
            f.write('echo ========================================\n')
            f.write('echo   FILE ORGANIZER UNDO\n')
            f.write('echo   by Abban Ali\n')
            f.write('echo ========================================\n')
            f.write('echo.\n')
            f.write(f'cd /d "{self.target_dir}"\n')
            f.write(f'python "{Path(__file__).resolve()}" -u\n')
            f.write('echo.\n')
            f.write('pause\n')
        
        sh_file = self.target_dir / "UNDO_ORGANIZE.sh"
        with open(sh_file, 'w') as f:
            f.write('#!/bin/bash\n')
            f.write('echo ""\n')
            f.write('echo "========================================"\n')
            f.write('echo "  FILE ORGANIZER UNDO"\n')
            f.write('echo "  by Abban Ali"\n')
            f.write('echo "========================================"\n')
            f.write('echo ""\n')
            f.write(f'cd "{self.target_dir}"\n')
            f.write(f'python3 "{Path(__file__).resolve()}" -u\n')
            f.write('read -p "Press Enter to continue..."\n')
        
        try:
            os.chmod(sh_file, 0o755)
        except:
            pass
        
        info_file = self.target_dir / "UNDO_INFO.txt"
        with open(info_file, 'w') as f:
            f.write("FILE ORGANIZER - UNDO INSTRUCTIONS\n")
            f.write("==================================\n\n")
            f.write("To restore files to original locations:\n\n")
            
            f.write("WINDOWS:\n")
            f.write("  1. Double-click UNDO_ORGANIZE.bat\n")
            f.write("  2. Or run in Command Prompt:\n")
            f.write(f"     python \"{Path(__file__).resolve()}\" -u\n\n")
            
            f.write("MAC/LINUX:\n")
            f.write("  1. Double-click UNDO_ORGANIZE.sh\n")
            f.write("  2. Or run in Terminal:\n")
            f.write(f"     python3 \"{Path(__file__).resolve()}\" -u\n\n")
            
            f.write("COMMANDS:\n")
            f.write("  organizer.py -u        Undo all\n")
            f.write("  organizer.py -u -n 5   Undo last 5 files\n")
            f.write("  organizer.py --history View history\n\n")
            
            f.write(f"State file: {self.state_file.name}\n")
            f.write(f"History:    {self.json_log.name}\n")
            f.write(f"Created:    {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    def _save_state(self):
        try:
            with open(self.state_file, 'wb') as f:
                pickle.dump({
                    'undo_log': self.undo_log,
                    'last_run': str(datetime.now()),
                    'target_dir': str(self.target_dir),
                    'count': self.organized_count
                }, f)
            return True
        except Exception as e:
            print(f"[WARN] Could not save state: {e}")
            return False
    
    def _load_state(self):
        try:
            if self.state_file.exists():
                with open(self.state_file, 'rb') as f:
                    data = pickle.load(f)
                    self.undo_log = data.get('undo_log', [])
                    self.organized_count = data.get('count', 0)
                    return True
            return False
        except Exception as e:
            print(f"[WARN] Could not load state: {e}")
            return False
    
    def _save_json_log(self):
        try:
            log_data = {
                'last_organization': str(datetime.now()),
                'files_moved': self.organized_count,
                'target_directory': str(self.target_dir),
                'operations': self.undo_log
            }
            
            history = []
            if self.json_log.exists():
                with open(self.json_log, 'r') as f:
                    try:
                        old_data = json.load(f)
                        history = old_data if isinstance(old_data, list) else [old_data]
                    except:
                        pass
            
            history.append(log_data)
            history = history[-10:]
            
            with open(self.json_log, 'w') as f:
                json.dump(history, f, indent=2)
                
        except Exception as e:
            print(f"[WARN] Could not save JSON log: {e}")


def main():
    parser = argparse.ArgumentParser(
        description='File Organizer with Full Undo Support - by Abban Ali',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  organizer.py                    Organize Downloads folder
  organizer.py ~/Desktop        Organize specific folder
  organizer.py -u                 Undo last organization
  organizer.py -u -n 5            Undo last 5 operations only
  organizer.py --dry-run          Preview without moving
  organizer.py --history          View past organizations
  organizer.py --reset            Complete reset (dangerous)

GitHub: github.com/AbbanAli
        """
    )
    
    parser.add_argument('path', nargs='?', help='Target directory (default: Downloads)')
    parser.add_argument('-u', '--undo', action='store_true', help='Undo organization')
    parser.add_argument('-n', '--number', type=int, metavar='N', help='Undo N specific operations')
    parser.add_argument('-d', '--dry-run', action='store_true', help='Preview only, no changes')
    parser.add_argument('--history', action='store_true', help='Show organization history')
    parser.add_argument('--reset', action='store_true', help='Complete reset - undo everything')
    parser.add_argument('-v', '--version', action='version', version='File Organizer 2.0 by Abban Ali (15 y/o)')
    
    args = parser.parse_args()
    
    organizer = FileOrganizer(args.path)
    
    if args.reset:
        organizer.reset()
    elif args.history:
        organizer.history()
    elif args.undo:
        organizer.undo(count=args.number)
    elif args.dry_run:
        organizer.organize(dry_run=True)
    else:
        organizer.organize()


if __name__ == "__main__":
    main()