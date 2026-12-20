# Windows: rebuild textures + Blender scene + Metal mesh export, then validate and sync to Resources.
$blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
& $blender -b -P "$PSScriptRoot\..\Blender\scripts\create_watch.py" --
python "$PSScriptRoot\validate_assets.py"
Copy-Item "$PSScriptRoot\..\Assets\Models\watch.*" "$PSScriptRoot\..\MacScreensaver\Resources\" -Force
