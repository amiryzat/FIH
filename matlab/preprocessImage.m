function pre = preprocessImage(rgb)
%PREPROCESSIMAGE Step 1 of the flowchart: resize, median denoise, HSV and
%grayscale conversion, CLAHE on the brightness (V) channel.
%   pre = preprocessImage(rgb) returns a struct with fields
%   rgb (resized, denoised), hsv (after CLAHE), enhanced (RGB after CLAHE)
%   and gray (grayscale of the enhanced image). All values are doubles in [0,1].

S = 256;                                   % every image is resized to S x S
if size(rgb, 3) == 1
    rgb = repmat(rgb, 1, 1, 3);
end
img = im2double(imresize(rgb, [S S]));
for c = 1:3                                % 5x5 median filter on each channel
    img(:, :, c) = medfilt2(img(:, :, c), [5 5], 'symmetric');
end
hsv = rgb2hsv(img);
% CLAHE on V only, so lighting is evened out while hue and saturation stay
hsv(:, :, 3) = adapthisteq(hsv(:, :, 3), 'ClipLimit', 0.01, 'NumTiles', [8 8]);
enhanced = hsv2rgb(hsv);

pre.rgb = img;
pre.hsv = hsv;
pre.enhanced = enhanced;
pre.gray = rgb2gray(enhanced);
end
