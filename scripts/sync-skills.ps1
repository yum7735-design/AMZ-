[CmdletBinding()]
param(
    [string]$SourceRoot = 'D:\Codex\home\skills',
    [string]$RepositoryRoot = (Split-Path -Parent $PSScriptRoot),
    [switch]$IncludeNewSkills,
    [string[]]$SkillNames,
    [switch]$Preview
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$destinationRoot = Join-Path $RepositoryRoot 'skills'
if (-not (Test-Path -LiteralPath $SourceRoot -PathType Container)) {
    throw "Skill source directory does not exist: $SourceRoot"
}
if (-not (Test-Path -LiteralPath $destinationRoot -PathType Container)) {
    throw "Repository skills directory does not exist: $destinationRoot"
}

$excludedDirectoryNames = @(
    '.git', '.venv', 'venv', 'node_modules', '__pycache__',
    'output', 'outputs', 'tmp', 'temp', 'cookies', '.agents', '.codex', '.aws',
    '.ssh', '.cache', 'downloads', 'artifacts'
)
$excludedFilePatterns = @(
    '.env', '.env.*', '*.pem', '*.key', '*credentials*.json',
    '*cookies*.json', 'cookies_raw.txt', '*.log', '*.pyc', '*.pyo', '*.bak',
    '*.pfx', '*.p12', '*.ppk', '*.kdbx', '.netrc', '.npmrc', '.pypirc',
    '.git-credentials', 'id_rsa*', 'id_ed25519*', '*session-state*',
    '*storage-state*', '*cookie*.txt', '*cookie*.csv', 'credentials', 'secrets.*'
)
$textExtensions = @(
    '.bat', '.cmd', '.ini', '.js', '.json', '.md', '.mjs', '.ps1', '.py',
    '.sh', '.toml', '.txt', '.yaml', '.yml', '.html', '.css', '.svg', '.ts',
    '.tsx', '.jsx', '.xml', '.sql', '.rst', '.gitignore'
)
$sensitivePattern = '(?i)(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|(app_secret|api[_-]?key|secret|token|password)\s*[:=]\s*["''][^"'']{8,})'
$additionalSensitivePattern = '(?im)(-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:gh[orsu]_|xox[baprs]-)[A-Za-z0-9_-]{16,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}|\bBearer\s+[A-Za-z0-9_.~+/-]{16,}|\b(?:https?|ssh)://[^/\s:@]+:[^/\s@]+@|(?:feishu\.cn|larksuite\.com)/base/[A-Za-z0-9]{12,}|\b(?:cookie|set-cookie)\s*:\s*[\w.-]+=[^;\s]{4,}|(?:app[_-]?secret|api[_-]?key|(?:base|access|refresh|github|feishu)[_-]?token|password|passwd|client[_-]?secret|cookie)["'']?\s*[:=]\s*(?:["''][^"''\r\n]{8,}["'']|[A-Za-z0-9_./+=-]{20,}\s*$))'

function Get-SkillFile {
    param([string]$Directory, [string]$SkillRoot, [string]$SkillName)
    foreach ($item in Get-ChildItem -LiteralPath $Directory -Force | Sort-Object Name) {
        $relativePath = $item.FullName.Substring($SkillRoot.Length + 1).Replace('\', '/')
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            Write-Warning "Skipping link: $SkillName/$relativePath"
            continue
        }
        if ($item.PSIsContainer) {
            if ($excludedDirectoryNames -contains $item.Name) {
                Write-Warning "Skipping excluded directory: $SkillName/$relativePath/"
                continue
            }
            Get-SkillFile -Directory $item.FullName -SkillRoot $SkillRoot -SkillName $SkillName
            continue
        }
        if (@($excludedFilePatterns | Where-Object { $item.Name -like $_ }).Count) {
            Write-Warning "Skipping excluded file: $SkillName/$relativePath"
            continue
        }
        if ($textExtensions -notcontains $item.Extension -and $item.Name -ne '.gitignore') {
            Write-Warning "Skipping unreviewed file type: $SkillName/$relativePath"
            continue
        }
        $item
    }
}

$destinationRoot = (Get-Item -LiteralPath $destinationRoot).FullName
if ((Get-Item -LiteralPath $destinationRoot).Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'Repository skills directory cannot be a link.'
}

$copiedFiles = 0
$newSkills = 0
$sourceSkills = Get-ChildItem -LiteralPath $SourceRoot -Directory | Sort-Object Name
foreach ($sourceSkill in $sourceSkills) {
    $name = $sourceSkill.Name
    if ($SkillNames -and $SkillNames -notcontains $name) { continue }
    $destinationSkill = Join-Path $destinationRoot $name
    $isNew = -not (Test-Path -LiteralPath $destinationSkill -PathType Container)
    if ($isNew -and -not $IncludeNewSkills) { continue }
    if ($sourceSkill.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        Write-Warning "Skipping linked Skill: $name"
        continue
    }
    if ($isNew -and ($name -notmatch '^[a-z0-9]+(?:-[a-z0-9]+)*$' -or
        -not (Test-Path -LiteralPath (Join-Path $sourceSkill.FullName 'SKILL.md') -PathType Leaf))) { continue }

    $plan = @(
        foreach ($file in Get-SkillFile -Directory $sourceSkill.FullName -SkillRoot $sourceSkill.FullName -SkillName $name) {
            $path = $file.FullName.Substring($sourceSkill.FullName.Length + 1).Replace('\', '/')
            $bytes = [IO.File]::ReadAllBytes($file.FullName)
            $strictUtf8 = [Text.UTF8Encoding]::new($false, $true)
            $stream = [IO.MemoryStream]::new($bytes, $false)
            $reader = [IO.StreamReader]::new($stream, $strictUtf8)
            try {
                $content = $reader.ReadToEnd()
                $blocked = $content -match $sensitivePattern -or $content -match $additionalSensitivePattern -or $content -match '\x00'
            } catch {
                if ($_.Exception.InnerException -isnot [Text.DecoderFallbackException] -and
                    $_.Exception -isnot [Text.DecoderFallbackException]) { throw }
                $blocked = $true
            } finally {
                $reader.Dispose()
            }
            if ($blocked) {
                Write-Warning "Skipping a file containing a possible credential or unreadable text: $name/$path"
            }
            [pscustomobject]@{ Bytes = $bytes; Path = $path; Blocked = $blocked }
        }
    )
    if ($isNew) {
        $blockedFiles = @($plan | Where-Object Blocked)
        $manifest = @($plan | Where-Object { $_.Path -ceq 'SKILL.md' })
        if ($blockedFiles.Count -or $manifest.Count -ne 1) {
            Write-Warning "Skipping new Skill pending review: $name"
            continue
        }
    }

    foreach ($entry in $plan | Where-Object { -not $_.Blocked }) {
        $destinationFile = Join-Path $destinationSkill $entry.Path
        $targetPath = $destinationSkill
        foreach ($part in @('') + @($entry.Path -split '/')) {
            if ($part) { $targetPath = Join-Path $targetPath $part }
            $target = Get-Item -LiteralPath $targetPath -Force -ErrorAction SilentlyContinue
            if ($target -and ($target.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Repository path is a link: $name/$($entry.Path)"
            }
        }
        if ($Preview) {
            if ($isNew) { Write-Output "Would add: $name/$($entry.Path)" }
            continue
        }
        $destinationDirectory = Split-Path -Parent $destinationFile
        if (-not (Test-Path -LiteralPath $destinationDirectory)) {
            New-Item -ItemType Directory -Path $destinationDirectory -Force | Out-Null
        }
        [IO.File]::WriteAllBytes($destinationFile, $entry.Bytes)
        $copiedFiles++
    }
    if ($isNew) { $newSkills++ }
}

Write-Output "Copied $copiedFiles files. Eligible new Skill directories: $newSkills. Preview: $Preview."
