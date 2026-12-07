function local = localDataset(dataDir)
%LOCALDATASET Copy the three Rastrelliger faughni folders to the local temp
%folder once and return that path. In MATLAB Online, reading many files
%straight from MATLAB Drive can fail part-way through a long run (files come
%back empty), while copyfile is reliable; on a desktop MATLAB this is just a
%fast one-off copy.
local = fullfile(tempdir, 'visio_images');
if ~isfolder(local) || numel(dir(fullfile(local, 'Rastrelliger*', '*.jpg'))) < 769
    if ~isfolder(local), mkdir(local); end
    copyfile(fullfile(dataDir, 'Rastrelliger*'), local);
end
end
