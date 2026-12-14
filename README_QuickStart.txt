PhenoBSA Windows Portable 1.3.5  |  Windows 10 / 11 x64
中文操作步骤请打开同目录中的「使用说明.txt」。

For an English first launch, extract the entire archive and run Start_in_English.cmd.
Use EN or ZH in the upper right to switch. The last choice is saved with this copy.

1. Extract the entire archive to a new writable folder on a drive with ample free space
   (e.g., F:\PhenoBSA-1.3.5). Do not run the EXE from inside the ZIP.
2. Double-click PhenoBSA.exe. The Portable edition includes its own Windows Python 3.12
   runtime for offline VCF analysis.
3. Follow the six highlights, choosing the goal and mode directly on the home page.
   Step 3 offers optional Clean Data, Raw Data and VCF presets. Finish to apply, or
   press Esc to discard. Use Quick guide on Home to replay. No job starts on Finish.
4. For FASTQ, select R1 and R2 for each sample and the matching reference FASTA.
   Local alignment needs WSL2 and the upstream tools. The workbench can also export
   Linux scripts. Initial tool installation and reference downloads may need a network.
5. Keep automatic scheduling enabled. In Raw Data mode, fastp reports are preserved.
   Enable the cleaned FASTQ option if you also want the trimmed pairs on disk.

If the browser does not open, run Launch_PhenoBSA_Debug.bat and check runs\studio_launcher.log.
