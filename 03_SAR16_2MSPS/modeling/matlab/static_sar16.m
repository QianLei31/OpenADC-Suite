function S=static_sar16(calibratedFile,oversample)
% Current-version entry point; v1 implementation is preserved in versions/.
if nargin<2, oversample=8; end
S=static_sar16_v2(calibratedFile,oversample,'matlab','v2/static_matlab_final');
end
