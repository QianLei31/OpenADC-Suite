function T=sar16_static_transfer(codes,x,P)
% Static metrics keep nonmonotonic transfers and unobserved finite-grid codes
% explicit. Endpoint normalization is analysis, never fed to reconstruction.
n=numel(codes); codes=double(codes(:)); counts=accumarray(codes+1,1,[65536 1]);
first=accumarray(codes+1,(1:n)',[65536 1],@min,Inf);
for j=65535:-1:1, first(j)=min(first(j),first(j+1)); end
indices=first(2:end); reached=isfinite(indices) & indices>1;
threshold=nan(65535,1); threshold(reached)=x(indices(reached))-abs(P.rampStep)/2;
negative=sum(diff(codes)<0); maxback=max(0,-min(diff(codes)));
covered=all(reached); dnl=nan(65534,1); inl=nan(65535,1); offset=NaN; gain=NaN;
if covered && negative==0
    lsb=(threshold(end)-threshold(1))/65534;
    dnl=diff(threshold)/lsb-1;
    inl=(threshold-(threshold(1)+(0:65534)'*lsb))/lsb;
    offset=threshold(1)+32767*lsb; gain=(P.q/lsb-1)*1e6;
end
density=counts(2:end-1)/mean(counts(2:end-1))-1;
T.counts=counts; T.threshold_V=threshold; T.DNL_LSB=dnl; T.INL_LSB=inl;
T.code_density_area_DNL_LSB=density;
T.summary=struct('covered_all_transitions',covered,'nonmonotonic_steps',negative, ...
    'max_backward_LSB',maxback,'unobserved_interior_codes_at_grid',sum(counts(2:end-1)==0), ...
    'DNL_min_LSB',min(dnl),'DNL_max_LSB',max(dnl),'INL_peak_LSB',max(abs(inl)), ...
    'gain_error_ppm',gain,'offset_equivalent_V',offset, ...
    'density_min_LSB',min(density),'density_max_LSB',max(density));
end
