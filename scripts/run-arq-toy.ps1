# ARQ toy test runner for local Ollama llama3:8b (@ http://localhost:11434).
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts/run-arq-toy.ps1
#   powershell -ExecutionPolicy Bypass -File scripts/run-arq-toy.ps1 -BaseUrl http://localhost:11434 -Model "llama3:8b"

param(
  [string]$BaseUrl = "http://localhost:11434",
  [string]$Model = "llama3:8b",
  [string]$LogRoot = "logs/arq-toy",
  [string]$PromptsFile = ""
)

if (-not $PromptsFile -or [string]::IsNullOrWhiteSpace($PromptsFile)) {
  $PromptsFile = Join-Path $PSScriptRoot "..\arq-toy-prompts.json"
  $PromptsFile = (Resolve-Path $PromptsFile).Path
}

function Ensure-Directory {
  param([string]$Path)
  if (-not (Test-Path $Path)) {
    New-Item -ItemType Directory -Path $Path | Out-Null
  }
}

function Invoke-ArqGenerate {
  param([string]$Prompt)
  $payload = @{model = $Model; prompt = $Prompt} | ConvertTo-Json -Depth 8
  try {
    $resp = Invoke-WebRequest -Uri "$BaseUrl/api/generate" -Method Post -ContentType "application/json" -Body $payload -UseBasicParsing -TimeoutSec 120
    return [System.Text.Encoding]::UTF8.GetString($resp.Content)
  } catch {
    return $_.Exception.Message
  }
}

function Invoke-ArqChat {
  param([object[]]$Messages)
  $payload = @{model = $Model; messages = $Messages} | ConvertTo-Json -Depth 8
  try {
    $resp = Invoke-WebRequest -Uri "$BaseUrl/api/chat" -Method Post -ContentType "application/json" -Body $payload -UseBasicParsing -TimeoutSec 120
    return [System.Text.Encoding]::UTF8.GetString($resp.Content)
  } catch {
    return $_.Exception.Message
  }
}

function Extract-ResponseText {
  param([string]$Ndjson)
  $lines = $Ndjson -split "`r?`n"
  $responses = @()
  foreach ($line in $lines) {
    if (-not [string]::IsNullOrWhiteSpace($line)) {
      try {
        $obj = $line | ConvertFrom-Json -ErrorAction Stop
        if ($obj.PSObject.Properties.Name -contains "response" -and $obj.response) {
          $responses += $obj.response
        } elseif ($obj.PSObject.Properties.Name -contains "message" -and $obj.message -and $obj.message.content) {
          $responses += $obj.message.content
        }
      } catch {
        # ignore malformed lines
      }
    }
  }
  return ($responses -join "")
}

function Try-ParseJson {
  param([string]$Text)
  try {
    return $Text | ConvertFrom-Json -ErrorAction Stop
  } catch {
    return $null
  }
}

function Extract-JsonFromText {
  param([string]$Text)

  $direct = Try-ParseJson -Text $Text
  if ($direct) { return $direct }

  $fence = [regex]::Match($Text, '```json\s*(.+?)\s*```', [System.Text.RegularExpressions.RegexOptions]::Singleline)
  if ($fence.Success) {
    $parsedFence = Try-ParseJson -Text $fence.Groups[1].Value
    if ($parsedFence) { return $parsedFence }
  }

  $brace = [regex]::Match($Text, '\{.*\}', [System.Text.RegularExpressions.RegexOptions]::Singleline)
  if ($brace.Success) {
    $parsedBrace = Try-ParseJson -Text $brace.Value
    if ($parsedBrace) { return $parsedBrace }
  }

  return $null
}

function Missing-Keys {
  param([object]$Parsed, [string[]]$ExpectedKeys)
  $missing = @()
  foreach ($k in $ExpectedKeys) {
    if (-not $Parsed.PSObject.Properties.Name -contains $k) {
      $missing += $k
    }
  }
  return $missing
}

function Build-PromptText {
  param([object]$Prompt)
  $arqJson = $Prompt.arq | ConvertTo-Json -Depth 10
  $text = @()
  if ($Prompt.preamble) { $text += $Prompt.preamble }
  $text += ""
  $text += "## ARQ Structured Query"
  $text += "```json"
  $text += $arqJson
  $text += "```"
  $text += ""
  $text += "## Task"
  $text += $Prompt.task
  return ($text -join "`n")
}

if (-not (Test-Path $PromptsFile)) {
  throw "Prompts file not found: $PromptsFile"
}

$promptData = Get-Content -Path $PromptsFile -Raw | ConvertFrom-Json

$tests = @()
foreach ($p in $promptData.prompts) {
  $promptText = Build-PromptText -Prompt $p
  if ($p.mode -eq "chat") {
    $messages = @(@{role = "user"; content = $promptText})
    $tests += @{
      Id = $p.id
      Mode = "chat"
      Messages = $messages
      ExpectedKeys = $p.expected_keys
      Description = $p.description
    }
  } else {
    $tests += @{
      Id = $p.id
      Mode = "generate"
      Prompt = $promptText
      ExpectedKeys = $p.expected_keys
      Description = $p.description
    }
  }
}

Ensure-Directory -Path $LogRoot

$results = @()
foreach ($t in $tests) {
  Write-Host "`n--- Running $($t.Id) ($($t.Mode)) ---"
  $raw = if ($t.Mode -eq "chat") {
    Invoke-ArqChat -Messages $t.Messages
  } else {
    Invoke-ArqGenerate -Prompt $t.Prompt
  }

  $rawPath = Join-Path $LogRoot ("{0}-raw.ndjson" -f $t.Id)
  Set-Content -Path $rawPath -Value $raw

  $responseText = Extract-ResponseText -Ndjson $raw
  $parsed = Extract-JsonFromText -Text $responseText

  $missing = if ($parsed) {
    Missing-Keys -Parsed $parsed -ExpectedKeys $t.ExpectedKeys
  } else {
    $t.ExpectedKeys
  }

  $pass = ($parsed -ne $null) -and ($missing.Count -eq 0)

  if (-not $parsed) {
    Write-Warning "Could not parse JSON response."
  }
  if ($missing.Count -gt 0) {
    Write-Warning "Missing keys: $($missing -join ', ')"
  }

  $results += [pscustomobject]@{
    id = $t.Id
    mode = $t.Mode
    description = $t.Description
    pass = $pass
    missing_keys = $missing
    raw_file = $rawPath
    response_text = $responseText.Trim()
    output_json = $parsed
  }
}

$summaryPath = Join-Path $LogRoot "summary.json"
$results | ConvertTo-Json -Depth 10 | Set-Content -Path $summaryPath

Write-Host "`nResults:"
foreach ($r in $results) {
  Write-Host ("{0}: {1}" -f $r.id, ($(if ($r.pass) {"PASS"} else {"FAIL"})))
}
Write-Host "Summary written to $summaryPath"

