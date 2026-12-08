$AppId = $args[0]
$Explorer = if ($AppId) {
    "https://developers.facebook.com/tools/explorer/?app_id=$AppId"
} else {
    "https://developers.facebook.com/tools/explorer/"
}

Start-Process "https://developers.facebook.com/apps/"
Start-Process $Explorer

Write-Host "Opened Meta App Dashboard and Graph API Explorer."
Write-Host "Generate a User Access Token with these minimal permissions:"
Write-Host "pages_show_list, pages_read_engagement, pages_read_user_content, pages_manage_posts, business_management,"
Write-Host "instagram_basic, instagram_content_publish, instagram_manage_insights."
Write-Host "Paste the token only into the local hidden prompt opened in the next step."
