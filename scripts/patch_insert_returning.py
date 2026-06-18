#!/usr/bin/env python3
"""DEPRECATED — one-off migration patch.

Retained for audit trail; not run in the current deploy pipeline.
"""
import sys

path = '/var/www/tcexam/shared/code/tce_functions_test.php'

with open(path, 'r') as f:
    lines = f.readlines()

# ── Patch 1: F_newTestLog ──
# Line 952 (1-indexed): ending "VALUES (...);" → add RETURNING testlog_id
# Lines 953-966: replace F_db_query + F_db_insert_id with RETURNING
for i in range(len(lines)):
    line = lines[i].rstrip()
    # Find the closing ); of the F_newTestLog INSERT
    if i >= 950 and i <= 955 and line == '\t\t);' and i > 0 and '$num_answers' in lines[i-1]:
        lines[i] = "\t\t) RETURNING testlog_id';\n"
        print(f"  [1a] Line {i+1}: Changed ); to RETURNING testlog_id")
        break

# Now fix the if block and remove F_db_insert_id
for i in range(len(lines)):
    line = lines[i].rstrip()
    if i >= 952 and i <= 960 and 'if (! $rl = F_db_query($sqll, $db))' in line:
        lines[i] = "    if ($rl = F_db_query($sqll, $db)) {\n"
        lines[i+1] = "        $log_row = pg_fetch_row($rl);\n"
        lines[i+2] = "        return (int)$log_row[0];\n"
        lines[i+3] = "    } else {\n"
        lines[i+4] = "        F_display_db_error(false);\n"
        lines[i+5] = "        return false;\n"
        lines[i+6] = "    }\n"
        lines[i+7] = "}\n"
        print(f"  [1b] Lines {i+1}-{i+8}: Replaced if block")
        # Remove the old lines
        for k in range(i+8, min(i+15, len(lines))):
            stripped = lines[k].strip()
            if stripped.startswith('// get inserted') or 'F_db_insert_id' in stripped and 'testlog' in stripped:
                lines[k] = ''
                print(f"  [1c] Line {k+1}: Removed")
            elif stripped == '}':
                lines[k] = ''
                print(f"  [1d] Line {k+1}: Removed extra closing brace")
        break

# ── Patch 2: F_createTest ──
# Find the closing ); of the F_createTest INSERT
for i in range(len(lines)):
    line = lines[i].rstrip()
    if i >= 1115 and i <= 1135 and line == '\t\t);' and i > 0 and '$date' in lines[i-1] and 'K_TABLE_TEST_USER' in ''.join(lines[max(0,i-15):i]):
        lines[i] = "\t\t) RETURNING testuser_id';\n"
        print(f"  [2a] Line {i+1}: Changed ); to RETURNING testuser_id")
        break

# Fix the if block
for i in range(len(lines)):
    line = lines[i].rstrip()
    if i >= 1115 and i <= 1140 and 'if (! $r = F_db_query($sql, $db))' in line and i > 1100:
        lines[i] = "    if ($r = F_db_query($sql, $db)) {\n"
        lines[i+1] = "        $testuser_row = pg_fetch_row($r);\n"
        lines[i+2] = "        $testuser_id = (int)$testuser_row[0];\n"
        lines[i+3] = "    } else {\n"
        lines[i+4] = "        F_display_db_error(false);\n"
        lines[i+5] = "        return false;\n"
        lines[i+6] = "    }\n"
        print(f"  [2b] Lines {i+1}-{i+7}: Replaced if block")
        # Remove old get inserted ID and F_db_insert_id lines
        for k in range(i+7, min(i+14, len(lines))):
            stripped = lines[k].strip()
            if stripped.startswith('// get inserted') or ('F_db_insert_id' in stripped and 'testuser' in stripped):
                lines[k] = ''
                print(f"  [2c] Line {k+1}: Removed: {stripped[:60]}")
        break

with open(path, 'w') as f:
    f.writelines(lines)

print("Done!")
