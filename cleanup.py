import sys

with open('backend/app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if 'platform_engagement_score' in line.lower():
        if 'st.platform_engagement_score,' in line:
            line = line.replace('st.platform_engagement_score,', '')
        elif '"Platform_Engagement_Score":' in line:
            continue
        elif 'sim_features["Platform_Engagement_Score"]' in line:
            continue
        elif 'candidate["Platform_Engagement_Score"]' in line:
            continue
        elif 'max_features["Platform_Engagement_Score"]' in line:
            continue
        elif 'engagement = int(row["platform_engagement_score"])' in line:
            line = '            engagement = 0\n'
        elif '"engagement":' in line and 'platform_engagement_score' in line:
            line = '            "engagement": 0,\n'
        elif '"platform_score":' in line and 'platform_engagement_score' in line:
            line = '            "platform_score": 0,\n'
        elif 'platform_engagement_score,' in line:
            line = line.replace('platform_engagement_score,', '')
        elif "int(data.get('platform_engagement_score', 50))," in line:
            line = line.replace("int(data.get('platform_engagement_score', 50)),", "")
        elif "'Platform_Engagement_Score':" in line:
            continue
    new_lines.append(line)

with open('backend/app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print('Done.')
